from typing import Any

from fastapi.testclient import TestClient

from tests.vehicle_helpers import API

CASES = f"{API}/diagnostic-cases"

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
MP3 = b"ID3\x03\x00" + b"\x00" * 64


def create_case(client: TestClient, vehicle_id: str, **extra: Any) -> dict[str, Any]:
    body = {"vehicle_id": vehicle_id, "symptoms": [{"code": "ac_not_working"}], **extra}
    response = client.post(CASES, json=body)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def upload(
    client: TestClient,
    case_id: str,
    content: bytes = PNG,
    media_type: str = "image/png",
    extension: str = "png",
    consent: bool = True,
) -> Any:
    return client.post(
        f"{CASES}/{case_id}/attachments",
        params={"consent": str(consent).lower()},
        content=content,
        headers={"Content-Type": media_type, "X-File-Extension": extension},
    )
