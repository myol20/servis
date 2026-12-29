import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from app.services.attachments import build_url_signer
from app.services.storage import LocalAttachmentStorage, StorageError
from tests.case_helpers import CASES, JPEG, MP3, PNG, create_case, upload
from tests.helpers import create_user, error_of
from tests.vehicle_helpers import API, create_vehicle, seed


@pytest.fixture
def owner(auth_app: FastAPI) -> TestClient:
    seed(auth_app)
    client, _ = create_user(auth_app, "sahip@example.com")
    return client


@pytest.fixture
def case_id(owner: TestClient) -> str:
    return str(create_case(owner, create_vehicle(owner)["id"])["id"])


def _stored(settings: Settings) -> list[Path]:
    root = Path(settings.attachment_storage_dir)
    return [p for p in root.rglob("*") if p.is_file()] if root.exists() else []


def _file_url(case_id: str, attachment_id: str) -> str:
    return f"{CASES}/{case_id}/attachments/{attachment_id}"


@pytest.mark.parametrize(
    ("content", "media_type", "extension", "expected"),
    [
        (PNG, "image/png", "png", "image/png"),
        (JPEG, "image/jpeg", "JPG", "image/jpeg"),
        (b"RIFF\x00\x00\x00\x00WEBPVP8 ", "image/webp", "webp", "image/webp"),
        (MP3, "audio/mpeg", "mp3", "audio/mpeg"),
        (b"RIFF\x00\x00\x00\x00WAVEfmt ", "audio/x-wav", "wav", "audio/wav"),
        (b"OggS" + b"\x00" * 16, "audio/ogg", "ogg", "audio/ogg"),
        (b"\x00\x00\x00\x18ftypM4A " + b"\x00" * 8, "audio/mp4", "m4a", "audio/mp4"),
        (b"\x1a\x45\xdf\xa3\x9f\x42\x82\x84webm", "audio/webm;codecs=opus", "webm", "audio/webm"),
    ],
)
def test_supported_attachments(
    owner: TestClient, case_id: str, content: bytes, media_type: str, extension: str, expected: str
) -> None:
    response = upload(owner, case_id, content, media_type, extension)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["media_type"] == expected
    assert body["size_bytes"] == len(content)
    assert "storage_key" not in body


@pytest.mark.parametrize(
    ("content", "media_type", "extension", "code"),
    [
        (b"MZ" + b"\x00" * 32, "image/png", "png", "attachment_content_mismatch"),
        (b"<script>alert(1)</script>", "image/jpeg", "jpg", "attachment_content_mismatch"),
        (JPEG, "image/png", "png", "attachment_content_mismatch"),
        (PNG, "image/png", "jpg", "attachment_content_mismatch"),
        (PNG, "image/png", "exe", "unsupported_media_type"),
        (b"%PDF-1.7", "application/pdf", "pdf", "unsupported_media_type"),
        (b"\x00\x00\x00\x18ftypmp42", "video/mp4", "mp4", "unsupported_media_type"),
        (b"<svg/>", "image/svg+xml", "svg", "unsupported_media_type"),
    ],
)
def test_spoofed_or_unsupported_files_are_rejected(
    owner: TestClient,
    case_id: str,
    settings: Settings,
    content: bytes,
    media_type: str,
    extension: str,
    code: str,
) -> None:
    status, error, _ = error_of(upload(owner, case_id, content, media_type, extension))
    assert (status, error) == (415, code)
    assert _stored(settings) == []


def test_oversized_and_empty_files_are_rejected(
    owner: TestClient, case_id: str, settings: Settings
) -> None:
    oversized = PNG + b"\x00" * settings.attachment_max_bytes
    assert error_of(upload(owner, case_id, oversized))[:2] == (413, "attachment_too_large")

    def chunks() -> Iterator[bytes]:
        yield PNG
        yield b"\x00" * settings.attachment_max_bytes

    streamed = owner.post(
        f"{CASES}/{case_id}/attachments",
        content=chunks(),
        headers={"Content-Type": "image/png", "X-File-Extension": "png"},
    )
    assert streamed.status_code == 413
    assert error_of(upload(owner, case_id, b""))[:2] == (422, "empty_attachment")
    assert _stored(settings) == []


def test_signed_download_url(owner: TestClient, case_id: str, settings: Settings) -> None:
    attachment = upload(owner, case_id).json()
    assert len(_stored(settings)) == 1
    file_url = _file_url(case_id, attachment["id"])

    issued = owner.post(f"{file_url}/download-url")
    assert issued.status_code == 200
    url = issued.json()["url"]
    query = parse_qs(urlsplit(url).query)
    expires = int(query["expires"][0])
    assert 0 < expires - int(time.time()) <= settings.attachment_url_ttl_seconds

    response = owner.get(f"{API}{url}")
    assert response.status_code == 200
    assert response.content == PNG
    assert response.headers["content-type"] == "image/png"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "no-store" in response.headers["cache-control"]

    assert owner.get(f"{file_url}/content").status_code == 422
    tampered = owner.get(
        f"{file_url}/content", params={"expires": expires + 60, "signature": query["signature"][0]}
    )
    assert error_of(tampered)[:2] == (403, "invalid_signature")

    other = upload(owner, case_id).json()
    reused = owner.get(f"{_file_url(case_id, other['id'])}/content?{urlsplit(url).query}")
    assert error_of(reused)[:2] == (403, "invalid_signature")


def test_expired_signed_url_is_rejected(auth_app: FastAPI, owner: TestClient, case_id: str) -> None:
    attachment = upload(owner, case_id).json()
    owner_id = uuid.UUID(owner.get(f"{API}/auth/me").json()["id"])
    expired = int(time.time()) - 1
    signature = auth_app.state.url_signer.sign(uuid.UUID(attachment["id"]), owner_id, expired)
    response = owner.get(
        f"{_file_url(case_id, attachment['id'])}/content",
        params={"expires": expired, "signature": signature},
    )
    assert error_of(response)[:2] == (403, "signature_expired")


def test_access_requires_consent(owner: TestClient, case_id: str) -> None:
    attachment = upload(owner, case_id, consent=False).json()
    assert attachment["consent_status"] == "pending"
    file_url = _file_url(case_id, attachment["id"])
    assert error_of(owner.post(f"{file_url}/download-url"))[:2] == (403, "consent_required")

    granted = owner.patch(file_url, json={"consent_status": "granted"}).json()
    assert granted["consent_status"] == "granted"
    url = owner.post(f"{file_url}/download-url").json()["url"]
    assert owner.get(f"{API}{url}").status_code == 200

    owner.patch(file_url, json={"consent_status": "revoked"})
    assert error_of(owner.get(f"{API}{url}"))[:2] == (403, "consent_required")
    assert error_of(owner.post(f"{file_url}/download-url"))[:2] == (403, "consent_required")
    assert owner.patch(file_url, json={"consent_status": "pending"}).status_code == 422


def test_attachment_limit(owner: TestClient, case_id: str, settings: Settings) -> None:
    for _ in range(settings.attachment_max_per_case):
        assert upload(owner, case_id).status_code == 201
    assert error_of(upload(owner, case_id))[:2] == (409, "attachment_limit_reached")


def test_deleting_removes_stored_files(owner: TestClient, settings: Settings) -> None:
    vehicle_id = create_vehicle(owner)["id"]
    first = create_case(owner, vehicle_id)["id"]
    second = create_case(owner, vehicle_id)["id"]
    attachment = upload(owner, first).json()
    upload(owner, first)
    upload(owner, second)
    assert len(_stored(settings)) == 3

    assert owner.delete(_file_url(first, attachment["id"])).status_code == 204
    assert len(_stored(settings)) == 2
    assert owner.delete(f"{CASES}/{first}").status_code == 204
    assert len(_stored(settings)) == 1
    assert owner.delete(f"{API}/vehicles/{vehicle_id}").status_code == 204
    assert _stored(settings) == []
    assert owner.get(f"{CASES}/{second}").status_code == 404


def test_storage_rejects_path_traversal(tmp_path: Path) -> None:
    storage = LocalAttachmentStorage(tmp_path)
    with pytest.raises(StorageError):
        storage.get("../secret")


def test_signing_key_requirements() -> None:
    with pytest.raises(ValueError, match="ATTACHMENT_SIGNING_KEY"):
        build_url_signer(Settings(_env_file=None, environment="production"))
    with pytest.raises(ValueError, match="ATTACHMENT_SIGNING_KEY"):
        build_url_signer(Settings(_env_file=None, attachment_signing_key=SecretStr("short")))
