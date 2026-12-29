import base64
import io
import json
import os
import socketserver
import struct
import threading
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import Engine, delete, select, update
from sqlalchemy.exc import DBAPIError

from app.core import totp
from app.core.config import Settings
from app.core.errors import AppError
from app.core.ssrf import UnsafeUrlError, is_public_address, parse_destination, post_json
from app.main import create_app
from app.models import (
    AuditLog,
    CaseAttachment,
    DiagnosticCase,
    Mechanic,
    MfaCredential,
    RoleName,
    User,
)
from app.models.knowledge import ImmutableRecordError
from app.services.case_handover import SHARE_POLICY_VERSION
from app.services.malware import EICAR, ClamAvScanner, SignatureScanner, build_scanner
from app.services.mfa import MFA_ROLES
from app.services.storage import ScannedStorage
from app.services.vin_decoder import VinDecoderError, build_vin_decoder
from tests.case_helpers import CASES, PNG, create_case, upload
from tests.feedback_helpers import Scenario, label_body, scenario
from tests.helpers import (
    NEW_PASSWORD,
    PASSWORD,
    audit_entries,
    create_user,
    db_session,
    login,
    new_client,
    register,
    request_reset_token,
)
from tests.test_auth_logging import logs as logs
from tests.test_mechanic import MECHANIC, OUTCOME, World, _document
from tests.test_mechanic import world as world
from tests.test_services import (
    APPOINTMENTS,
    MANAGE,
    PDF,
    assign_manager,
    branch_id,
    branch_payload,
    next_weekday,
    upload_document,
)
from tests.test_vehicles import VIN
from tests.vehicle_helpers import API, count, create_vehicle, seed

MFA = f"{API}/auth/mfa"
XSS = '<script>alert("x")</script><img src=x onerror=alert(1)>'


# Rate limiting


def _assert_limited(response: Any) -> None:
    assert response.status_code == 429, response.text
    assert response.json()["code"] == "too_many_requests"
    assert int(response.headers["Retry-After"]) >= 1


def test_login_brute_force_is_rate_limited(auth_app: FastAPI) -> None:
    client = new_client(auth_app)
    register(client, "hedef@example.com")
    limit = auth_app.state.settings.login_max_failures_per_pair
    for attempt in range(limit):
        assert login(client, "hedef@example.com", f"yanlis-parola-{attempt}").status_code == 401
    _assert_limited(login(client, "hedef@example.com", "yanlis-parola-son"))
    # Even the right password is refused while the window is open.
    _assert_limited(login(client, "hedef@example.com"))


def test_distributed_login_brute_force_hits_account_limit(auth_app: FastAPI) -> None:
    register(new_client(auth_app), "hedef@example.com")
    limit = auth_app.state.settings.login_max_failures_per_account
    for attempt in range(limit):
        client = new_client(auth_app, f"198.51.100.{attempt + 1}")
        assert login(client, "hedef@example.com", "yanlis-parola").status_code == 401
    _assert_limited(login(new_client(auth_app, "198.51.100.200"), "hedef@example.com"))


def test_register_and_reset_are_rate_limited(auth_app: FastAPI) -> None:
    settings = auth_app.state.settings
    settings.register_max_per_ip = 3
    client = new_client(auth_app)
    for index in range(3):
        assert register(client, f"k{index}@example.com").status_code == 202
    _assert_limited(register(client, "k9@example.com"))

    for _ in range(settings.forgot_password_max_per_account):
        response = client.post(f"{API}/auth/forgot-password", json={"email": "k0@example.com"})
        assert response.status_code == 202
    _assert_limited(client.post(f"{API}/auth/forgot-password", json={"email": "k0@example.com"}))

    body = {"token": "gecersiz", "new_password": NEW_PASSWORD}
    for _ in range(settings.reset_password_max_per_ip):
        assert client.post(f"{API}/auth/reset-password", json=body).status_code == 400
    _assert_limited(client.post(f"{API}/auth/reset-password", json=body))


def test_messages_are_rate_limited(world: World) -> None:
    world.app.state.settings.case_messages_max_per_user = 2
    mechanic, assignment_id = world.working()
    for client, url in (
        (world.owner, f"{world.owned(assignment_id)}/messages"),
        (mechanic, f"{world.url}/messages"),
    ):
        for _ in range(2):
            assert client.post(url, json={"body": "Merhaba"}).status_code == 201
        _assert_limited(client.post(url, json={"body": "Merhaba"}))


# MFA


@pytest.fixture
def mfa_app(settings: Settings, migrated_engine: Engine) -> FastAPI:
    return create_app(settings.model_copy(update={"mfa_enforced": True}), migrated_engine)


def _code(secret: str, offset: int = 0) -> str:
    return totp.code_at(secret, totp.current_step() + offset)


def enable_mfa(client: TestClient) -> tuple[str, list[str]]:
    enrolled = client.post(f"{MFA}/enroll", json={"password": PASSWORD})
    assert enrolled.status_code == 200, enrolled.text
    assert enrolled.headers["Cache-Control"] == "private, no-store"
    secret = enrolled.json()["secret"]
    assert enrolled.json()["otpauth_uri"].startswith("otpauth://totp/")
    confirmed = client.post(f"{MFA}/confirm", json={"code": _code(secret)})
    assert confirmed.status_code == 200, confirmed.text
    return secret, confirmed.json()["recovery_codes"]


def test_totp_matches_rfc6238_vector() -> None:
    secret = base64.b32encode(b"12345678901234567890").decode()
    assert totp.code_at(secret, totp.current_step(59)) == "287082"
    assert totp.match_step(secret, "287082", 59) == 1
    assert totp.match_step(secret, "287082", 59 + 120) is None


@pytest.mark.parametrize("role", MFA_ROLES)
def test_staff_roles_require_mfa(mfa_app: FastAPI, role: RoleName) -> None:
    client, _ = create_user(mfa_app, "personel@example.com", role)
    assert client.get(f"{API}/auth/me").json()["mfa_pending"] is True
    blocked = client.get(f"{API}/vehicles")
    assert blocked.status_code == 403 and blocked.json()["code"] == "mfa_required"
    assert client.get(MFA).json() == {"required": True, "enabled": False, "verified": False}

    secret, _ = enable_mfa(client)
    assert client.get(f"{API}/vehicles").status_code == 200
    assert client.post(f"{MFA}/disable", json={"code": _code(secret, 1)}).status_code == 403

    again = new_client(mfa_app)
    assert login(again, "personel@example.com").json()["mfa_pending"] is True
    assert again.get(f"{API}/vehicles").status_code == 403
    assert again.post(f"{MFA}/verify", json={"code": _code(secret, 1)}).status_code == 204
    assert again.get(f"{API}/vehicles").status_code == 200


def test_vehicle_owner_is_not_forced_into_mfa(mfa_app: FastAPI) -> None:
    client, _ = create_user(mfa_app, "sahip@example.com")
    assert client.get(f"{API}/auth/me").json()["mfa_pending"] is False
    assert client.get(f"{API}/vehicles").status_code == 200


def test_mfa_codes_cannot_be_replayed_and_recovery_works_once(
    mfa_app: FastAPI, engine: Engine
) -> None:
    client, user_id = create_user(mfa_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    secret, codes = enable_mfa(client)
    with db_session(engine) as db:
        stored = db.scalars(select(MfaCredential)).one()
        assert secret.encode() not in stored.secret_encrypted
        assert all(code not in json.dumps(stored.recovery_code_hashes) for code in codes)

    second = new_client(mfa_app)
    login(second, "admin@example.com")
    with db_session(engine) as db:
        used = db.scalars(select(MfaCredential.last_used_step)).one()
    assert used is not None
    replay = second.post(f"{MFA}/verify", json={"code": totp.code_at(secret, used)})
    assert replay.status_code == 400
    assert second.post(f"{MFA}/verify", json={"code": codes[0]}).status_code == 204
    assert len(audit_entries(engine, "auth.mfa_recovery_used")) == 1

    third = new_client(mfa_app)
    login(third, "admin@example.com")
    assert third.post(f"{MFA}/verify", json={"code": codes[0]}).status_code == 400
    assert audit_entries(engine, "auth.mfa_enabled")[0].actor_user_id == user_id


def test_mfa_brute_force_is_rate_limited(mfa_app: FastAPI) -> None:
    client, _ = create_user(mfa_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    secret, _ = enable_mfa(client)
    other = new_client(mfa_app)
    login(other, "admin@example.com")
    valid = {_code(secret, offset) for offset in (-1, 0, 1, 2)}
    wrong = next(f"{n:06d}" for n in range(100) if f"{n:06d}" not in valid)
    for _ in range(mfa_app.state.settings.mfa_max_failures_per_user):
        assert other.post(f"{MFA}/verify", json={"code": wrong}).status_code == 400
    _assert_limited(other.post(f"{MFA}/verify", json={"code": _code(secret, 1)}))


def test_mfa_enrollment_requires_password(mfa_app: FastAPI) -> None:
    client, _ = create_user(mfa_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    response = client.post(f"{MFA}/enroll", json={"password": "yanlis-parola"})
    assert response.status_code == 400


def test_production_rejects_disabled_controls() -> None:
    for override in (
        {"mfa_enforced": False},
        {"malware_scanner": "signature"},
        {"outbound_allow_private_hosts": True},
        {"hsts_max_age_seconds": 0},
    ):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, environment="production", **override)
    with pytest.raises(ValueError, match="CLAMAV_HOST"):
        build_scanner(Settings(_env_file=None, environment="production"))


# IDOR matrix


def _parameterized_operations(app: FastAPI) -> set[tuple[str, str]]:
    return {
        (method.upper(), path)
        for path, operations in app.openapi()["paths"].items()
        if "{" in path
        for method in operations
    }


def _fill(path: str, ids: dict[str, str]) -> str:
    for name, value in ids.items():
        path = path.replace("{" + name + "}", value)
    return path


def _request_for(method: str, path: str, ids: dict[str, str]) -> dict[str, Any]:
    if path.endswith("/content") and "attachments" in path:
        return {"params": {"expires": 0, "signature": "0" * 64}}
    if method == "POST" and path.endswith("/attachments"):
        return {"content": PNG, "headers": {"Content-Type": "image/png", "X-File-Extension": "png"}}
    if method == "POST" and path.endswith("/documents"):
        return {
            "params": {"document_type": "tax_certificate"},
            "content": PDF,
            "headers": {"Content-Type": "application/pdf", "X-File-Extension": "pdf"},
        }
    bodies: list[tuple[str, dict[str, Any]]] = [
        ("/maintenance-records", {"performed_on": "2026-01-01", "maintenance_type": "periodic"}),
        ("/symptoms", {"symptoms": [{"code": "tire_flat"}]}),
        ("/attachments/{attachment_id}", {"consent_status": "revoked"}),
        ("/shares", {"scopes": ["symptoms"], "policy_version": SHARE_POLICY_VERSION}),
        ("/messages", {"body": "Merhaba"}),
        ("/repair-outcome/decision", {"decision": "confirm"}),
        ("/repair-outcome", OUTCOME),
        ("/feedback", {"verdict": "accurate"}),
        ("/satisfaction", {"score": 5}),
        ("/reviews", {"kind": "routing", "failed": False}),
        ("/labels", label_body(ids["outcome_id"], ids["fault_id"])),
        ("/labels/{label_id}/review", {"decision": "verify"}),
        ("/mechanic/cases/{case_id}", {"action": "accept"}),
        ("/appointment", {"decision": "confirm"}),
        ("/appointments/{appointment_id}", {"decision": "confirm"}),
        ("/appointments/{appointment_id}/assignments", {"mechanic_id": ids["mechanic_id"]}),
        ("/mechanics", {"email": "usta@example.com"}),
        ("/phone-verification/confirm", {"code": "123456"}),
        ("/vehicles/{vehicle_id}", {"nickname": "ele gecirildi"}),
        ("/diagnostic-cases/{case_id}", {"description": "ele gecirildi"}),
        ("/branches/{branch_id}", {"name": "ele gecirildi"}),
    ]
    if method in {"POST", "PATCH"}:
        for suffix, body in bodies:
            if path.endswith(suffix):
                return {"json": body}
    return {}


def _idor_ids(case: Scenario) -> dict[str, str]:
    world = case.world
    label_id = case.verified_label()
    suggestion_id = case.suggestion()
    with db_session(world.engine) as db:
        row = db.get(DiagnosticCase, uuid.UUID(world.case_id))
        assert row is not None
        vehicle_id = str(row.vehicle_id)
        mechanic_id = str(db.scalars(select(Mechanic.id)).one())
    maintenance = world.owner.post(
        f"{API}/vehicles/{vehicle_id}/maintenance-records",
        json={"performed_on": "2026-01-01", "maintenance_type": "periodic"},
    )
    assert maintenance.status_code == 201, maintenance.text
    attachment = upload(world.owner, world.case_id)
    if attachment.status_code != 201:
        # The confirmed case is closed; attach directly so the route still has a target.
        key = world.app.state.attachment_storage.put(PNG)
        with db_session(world.engine) as db:
            stored = CaseAttachment(
                case_id=uuid.UUID(world.case_id),
                storage_key=key,
                media_type="image/png",
                size_bytes=len(PNG),
                consent_status="granted",
            )
            db.add(stored)
            db.commit()
            attachment_id = str(stored.id)
    else:
        attachment_id = attachment.json()["id"]
    applicant, _ = create_user(world.app, "basvuran@example.com", RoleName.SERVICE_MANAGER)
    created = applicant.post(
        f"{MANAGE}/applications",
        json={"legal_name": "SENTETİK Yeni Şirket", "branch": branch_payload()},
    )
    assert created.status_code == 201, created.text
    application_id = created.json()["id"]
    document = upload_document(applicant, application_id)
    assert document.status_code == 201, document.text
    pending, pending_id = world.mechanic("aday@example.com", status="pending")
    mechanic_document = _document(pending)
    assert mechanic_document.status_code == 201, mechanic_document.text
    return {
        "vehicle_id": vehicle_id,
        "record_id": maintenance.json()["id"],
        "case_id": world.case_id,
        "attachment_id": attachment_id,
        "appointment_id": world.appointment_id,
        "assignment_id": case.assignment_id,
        "suggestion_id": suggestion_id,
        "branch_id": str(world.branch),
        "mechanic_id": mechanic_id,
        "application_id": application_id,
        "document_id": document.json()["id"],
        "label_id": label_id,
        "fault_id": case.fault_id,
        "outcome_id": case.outcome_id,
        "user_id": str(world.owner_id),
        "request_id": str(uuid.uuid4()),
        "role": "mechanic",
        "pending_mechanic_id": str(pending_id),
        "mechanic_document_id": mechanic_document.json()["id"],
    }


def test_idor_matrix_covers_every_resource_route(world: World) -> None:
    case = scenario(world)
    ids = _idor_ids(case)
    stranger, _ = create_user(world.app, "yabanci@example.com")
    other_manager, manager_id = create_user(
        world.app, "diger-yonetici@example.com", RoleName.SERVICE_MANAGER
    )
    assign_manager(world.engine, "B", manager_id)
    other_mechanic, _ = world.mechanic("diger-usta@example.com")

    failures: list[str] = []
    checked = 0
    for method, path in sorted(_parameterized_operations(world.app)):
        relative = path.removeprefix(API)
        if relative == "/services/{branch_id}":
            continue  # Public listing of verified branches.
        target = ids
        if relative.startswith("/mechanics/"):
            target = {
                **ids,
                "mechanic_id": ids["pending_mechanic_id"],
                "document_id": ids["mechanic_document_id"],
            }
        url = _fill(path, target)
        options = _request_for(method, path, ids)

        attackers = [stranger]
        if relative.startswith("/service-management/"):
            attackers.append(other_manager)
        if relative.startswith(("/mechanic/", "/mechanics/")):
            attackers.append(other_mechanic)
        for attacker in attackers:
            response = attacker.request(method, url, **options)
            checked += 1
            if response.status_code not in {403, 404}:
                failures.append(f"{method} {path} -> {response.status_code} {response.text}")
    assert not failures, "\n".join(failures)
    assert checked > 60

    # Nested identifiers of another account under the attacker's own parent resource.
    own_vehicle = create_vehicle(stranger)["id"]
    own_case = create_case(stranger, own_vehicle)["id"]
    own_branch = str(branch_id(world.engine, "B1"))
    nested = [
        (
            stranger,
            "DELETE",
            f"{API}/vehicles/{own_vehicle}/maintenance-records/{ids['record_id']}",
            None,
        ),
        (stranger, "DELETE", f"{CASES}/{own_case}/attachments/{ids['attachment_id']}", None),
        (stranger, "GET", f"{CASES}/{own_case}/assignments/{ids['assignment_id']}/messages", None),
        (
            stranger,
            "POST",
            f"{CASES}/{own_case}/suggestions/{ids['suggestion_id']}/feedback",
            {"verdict": "accurate"},
        ),
        (
            stranger,
            "POST",
            f"{APPOINTMENTS}/preview",
            {
                "case_id": ids["case_id"],
                "branch_id": ids["branch_id"],
                "requested_at": next_weekday(),
            },
        ),
        (
            stranger,
            "POST",
            CASES,
            {"vehicle_id": ids["vehicle_id"], "symptoms": [{"code": "ac_not_working"}]},
        ),
        (
            other_manager,
            "PATCH",
            f"{MANAGE}/branches/{own_branch}/appointments/{ids['appointment_id']}",
            {"decision": "confirm"},
        ),
        (
            other_manager,
            "POST",
            f"{MANAGE}/branches/{own_branch}/assignments/{ids['assignment_id']}/cancel",
            None,
        ),
    ]
    for client, method, url, body in nested:
        response = client.request(method, url, json=body)
        assert response.status_code in {403, 404}, f"{method} {url} -> {response.text}"

    assert world.owner.get(f"{API}/vehicles/{ids['vehicle_id']}").status_code == 200
    assert world.owner.get(f"{CASES}/{ids['case_id']}").status_code == 200
    assert world.owner.get(f"{APPOINTMENTS}/{ids['appointment_id']}").status_code == 200


# XSS, CSRF, SSRF, injection


def test_xss_payloads_are_neutralized(world: World) -> None:
    _, assignment_id = world.working()
    sent = world.owner.post(f"{world.owned(assignment_id)}/messages", json={"body": XSS})
    assert sent.status_code == 201
    assert "<script" not in sent.json()["body"] and "<img" not in sent.json()["body"]

    patched = world.owner.patch(f"{CASES}/{world.case_id}", json={"description": XSS})
    assert patched.headers["Content-Type"].startswith("application/json")
    assert patched.headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'none'" in patched.headers["Content-Security-Policy"]

    html = upload(world.owner, world.case_id, XSS.encode(), "text/html", "html")
    assert html.status_code == 415
    disguised = upload(world.owner, world.case_id, XSS.encode(), "image/png", "png")
    assert disguised.status_code == 415


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://evil.example"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Referer": "https://evil.example/form"},
    ],
)
def test_csrf_is_rejected(auth_app: FastAPI, headers: dict[str, str]) -> None:
    client, _ = create_user(auth_app, "sahip@example.com")
    for path in ("/auth/logout", "/privacy/account-deletion", "/vehicles"):
        response = client.post(f"{API}{path}", headers=headers, json={})
        assert response.status_code == 403
        assert response.json()["code"] == "csrf_rejected"
    assert client.get(f"{API}/auth/me").status_code == 200
    allowed = client.post(f"{API}/auth/logout", headers={"Origin": "http://localhost:3000"})
    assert allowed.status_code == 204


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "https://169.254.169.254/latest/meta-data",
        "https://10.0.0.5/",
        "https://192.168.1.1/",
        "https://[::1]/",
        "https://[::ffff:127.0.0.1]/",
        "https://localhost/",
        "https://metadata.google.internal/",
        "file:///etc/passwd",
        "gopher://example.com/",
        "https://user:pass@example.com/",
    ],
)
def test_ssrf_destinations_are_rejected(settings: Settings, url: str) -> None:
    with pytest.raises(UnsafeUrlError):
        parse_destination(url, allow_http=True, allow_private=False)
    configured = settings.model_copy(
        update={"vin_decoder_provider": "http", "vin_decoder_url": url}
    )
    with pytest.raises(ValueError, match="VIN_DECODER_URL"):
        build_vin_decoder(configured)


@pytest.mark.parametrize(
    "address", ["127.0.0.1", "10.1.2.3", "169.254.169.254", "100.64.0.1", "::1"]
)
def test_ssrf_blocks_hosts_resolving_to_internal_addresses(address: str) -> None:
    assert not is_public_address(address)
    destination = parse_destination(
        "https://decoder.example/vin", allow_http=False, allow_private=False
    )
    with pytest.raises(UnsafeUrlError):
        post_json(
            destination,
            b"{}",
            {},
            timeout=1,
            max_bytes=10,
            allow_private=False,
            resolver=lambda _host, _port: ["93.184.216.34", address],
        )


def test_vin_decoder_refuses_numeric_loopback_alias(settings: Settings) -> None:
    configured = settings.model_copy(
        update={"vin_decoder_provider": "http", "vin_decoder_url": "http://2130706433:9/"}
    )
    try:
        decoder = build_vin_decoder(configured)
    except ValueError:
        return
    with pytest.raises(VinDecoderError):
        decoder.decode(VIN)


def test_sql_injection_payloads_are_inert(auth_app: FastAPI, engine: Engine) -> None:
    client, _ = create_user(auth_app, "sahip@example.com")
    seed(auth_app)
    payload = "'; DROP TABLE users; --"
    vehicle = create_vehicle(client, nickname=payload)
    assert client.get(f"{API}/vehicles/{vehicle['id']}").json()["nickname"] == payload
    assert client.get(f"{API}/vehicles/1 OR 1=1").status_code == 404
    assert client.get(f"{API}/services/search", params={"city": "' OR '1'='1"}).status_code in {
        200,
        422,
    }
    assert count(engine, User) == 1


# Security headers


def test_security_headers_are_present(auth_app: FastAPI) -> None:
    client = new_client(auth_app)
    for response in (
        client.get(f"{API}/health"),
        client.get(f"{API}/auth/me"),
        client.get("/yok"),
        client.post(f"{API}/auth/login", headers={"Origin": "https://evil.example"}),
    ):
        headers = response.headers
        assert headers["Strict-Transport-Security"].startswith("max-age=31536000")
        assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
        assert headers["X-Frame-Options"] == "DENY"
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert headers["Referrer-Policy"] == "no-referrer"
        assert headers["Cache-Control"] == "no-store"


# Malware scanning


class _FakeClamd(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    reply: bytes | None = None


class _ClamdHandler(socketserver.BaseRequestHandler):
    def _read(self, size: int) -> bytes:
        data = b""
        while len(data) < size:
            part = self.request.recv(size - len(data))
            if not part:
                raise ConnectionError
            data += part
        return data

    def handle(self) -> None:
        assert self._read(10) == b"zINSTREAM\0"
        content = b""
        while size := struct.unpack(">I", self._read(4))[0]:
            content += self._read(size)
        server = self.server
        assert isinstance(server, _FakeClamd)
        reply = server.reply
        if reply is None:
            found = content.startswith(EICAR)
            reply = b"stream: Eicar-Test-Signature FOUND\0" if found else b"stream: OK\0"
        self.request.sendall(reply)


@pytest.fixture
def clamd() -> Iterator[_FakeClamd]:
    server = _FakeClamd(("127.0.0.1", 0), _ClamdHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def _clam_app(settings: Settings, engine: Engine, port: int) -> FastAPI:
    configured = settings.model_copy(
        update={"malware_scanner": "clamav", "clamav_host": "127.0.0.1", "clamav_port": port}
    )
    app = create_app(configured, engine)
    assert isinstance(app.state.malware_scanner, ClamAvScanner)
    return app


def _stored_files(settings: Settings) -> list[Path]:
    root = Path(settings.attachment_storage_dir)
    return [p for p in root.rglob("*") if p.is_file()] if root.exists() else []


def _assert_eicar_rejected(app: FastAPI, settings: Settings) -> None:
    seed(app)
    owner, _ = create_user(app, "sahip@example.com")
    case_id = create_case(owner, create_vehicle(owner)["id"])["id"]
    rejected = upload(owner, case_id, EICAR)
    assert rejected.status_code == 422, rejected.text
    assert rejected.json()["code"] == "malware_detected"
    assert _stored_files(settings) == []
    assert upload(owner, case_id, PNG).status_code == 201

    mechanic, _ = create_user(app, "usta@example.com", RoleName.MECHANIC)
    profile = mechanic.post(
        f"{MECHANIC}/profile",
        json={"credentials_summary": "SENTETİK deneyim", "specialties": ["climate"]},
    )
    assert profile.status_code == 200, profile.text
    assert _document(mechanic, EICAR).json()["code"] == "malware_detected"

    manager, _ = create_user(app, "yonetici@example.com", RoleName.SERVICE_MANAGER)
    created = manager.post(
        f"{MANAGE}/applications",
        json={"legal_name": "SENTETİK Yeni Şirket", "branch": branch_payload()},
    )
    assert created.status_code == 201, created.text
    assert upload_document(manager, created.json()["id"], EICAR).json()["code"] == (
        "malware_detected"
    )


def test_eicar_upload_is_rejected_by_clamav(
    settings: Settings, migrated_engine: Engine, clamd: _FakeClamd
) -> None:
    _assert_eicar_rejected(_clam_app(settings, migrated_engine, clamd.server_address[1]), settings)


def test_eicar_upload_is_rejected_in_development(auth_app: FastAPI, settings: Settings) -> None:
    assert isinstance(auth_app.state.malware_scanner, SignatureScanner)
    _assert_eicar_rejected(auth_app, settings)


@pytest.mark.skipif(not os.environ.get("TEST_CLAMAV_PORT"), reason="TEST_CLAMAV_PORT is not set")
def test_eicar_upload_is_rejected_by_real_clamd(
    settings: Settings, migrated_engine: Engine
) -> None:
    port = int(os.environ["TEST_CLAMAV_PORT"])
    _assert_eicar_rejected(_clam_app(settings, migrated_engine, port), settings)


def test_clamav_fails_closed(
    settings: Settings, migrated_engine: Engine, clamd: _FakeClamd
) -> None:
    clamd.reply = b"INSTREAM size limit exceeded. ERROR\0"
    app = _clam_app(settings, migrated_engine, clamd.server_address[1])
    seed(app)
    owner, _ = create_user(app, "sahip@example.com")
    case_id = create_case(owner, create_vehicle(owner)["id"])["id"]
    response = upload(owner, case_id, PNG)
    assert response.status_code == 503 and response.json()["code"] == "scanner_unavailable"
    assert _stored_files(settings) == []

    with pytest.raises(AppError) as caught:
        ClamAvScanner("127.0.0.1", 1, 1).scan(PNG)
    assert caught.value.code == "scanner_unavailable"


def test_storage_scans_direct_writes(auth_app: FastAPI) -> None:
    storage = auth_app.state.attachment_storage
    assert isinstance(storage, ScannedStorage)
    with pytest.raises(AppError):
        storage.put(EICAR)


# Immutable audit log


def test_audit_log_is_immutable(auth_app: FastAPI, engine: Engine) -> None:
    create_user(auth_app, "sahip@example.com")
    with db_session(engine) as db:
        entry = db.scalars(select(AuditLog)).first()
        assert entry is not None
        entry.action = "degistirildi"
        with pytest.raises(ImmutableRecordError):
            db.flush()
        db.rollback()
        entry = db.scalars(select(AuditLog)).first()
        db.delete(entry)
        with pytest.raises(ImmutableRecordError):
            db.flush()
        db.rollback()

    for statement in (update(AuditLog).values(action="degistirildi"), delete(AuditLog)):
        with pytest.raises(DBAPIError, match="immutable"), engine.begin() as connection:
            connection.execute(statement)
    if engine.dialect.name == "postgresql":
        with pytest.raises(DBAPIError, match="immutable"), engine.begin() as connection:
            connection.exec_driver_sql("TRUNCATE audit_logs")
    assert count(engine, AuditLog) == 2


# Log hygiene


def test_logs_contain_no_password_token_or_full_vin(
    auth_app: FastAPI, engine: Engine, logs: io.StringIO
) -> None:
    seed(auth_app)
    client, _ = create_user(auth_app, "sahip@example.com")
    session_token = client.cookies["oto_session"]
    vehicle = create_vehicle(client, vin=VIN, plate="00ZZ1234")
    client.get(f"{API}/vehicles/{vehicle['id']}")
    client.patch(f"{API}/vehicles/{vehicle['id']}", json={"vin": VIN, "nickname": f"Araç {VIN}"})
    client.post(f"{API}/vehicles/vin-decode", json={"vin": VIN})
    client.post(f"{API}/vehicles", json={"vin": VIN, "unknown": VIN})
    case = create_case(client, vehicle["id"], description=f"Şasi {VIN}")
    upload(client, case["id"], EICAR)
    secret, codes = enable_mfa(client)
    reset_token = request_reset_token(auth_app, client, "sahip@example.com")
    assert client.get(f"{API}/privacy/export").status_code == 200
    deleted = client.post(
        f"{API}/privacy/account-deletion",
        json={"password": PASSWORD, "confirmation": "HESABIMI SIL"},
    )
    assert deleted.status_code == 204

    output = logs.getvalue()
    assert "account_deleted" in output and "malware_detected" in output
    with db_session(engine) as db:
        audit = json.dumps([e.metadata_json for e in db.scalars(select(AuditLog))])
    for value in (PASSWORD, session_token, reset_token, VIN, VIN.lower(), secret, *codes):
        assert value not in output
        assert value not in audit
