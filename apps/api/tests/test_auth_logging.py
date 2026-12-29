import io
import json
import logging
import uuid
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from sqlalchemy import Engine, select

from app.core.logging import JsonFormatter
from app.core.redaction import MASK, redact_text
from app.core.security import hash_token
from app.models import AuditLog, RoleName
from app.services.audit import AuditAction, record_audit
from tests.helpers import (
    NEW_PASSWORD,
    PASSWORD,
    create_user,
    db_session,
    login,
    new_client,
    register,
    request_reset_token,
)

EMAIL = "gizli.kullanici@example.com"
WRONG = "Yanlis-Deneme-Parolasi"
WEAK = "kisa-parola"


@pytest.fixture
def logs(auth_app: FastAPI) -> Iterator[io.StringIO]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    previous = root.level
    root.setLevel(logging.DEBUG)
    root.addHandler(handler)
    try:
        yield stream
    finally:
        root.removeHandler(handler)
        root.setLevel(previous)


def test_logs_contain_no_password_token_or_full_email(
    auth_app: FastAPI, engine: Engine, logs: io.StringIO
) -> None:
    client = new_client(auth_app)
    register(client, EMAIL)
    register(client, EMAIL)
    register(client, "zayif@example.com", password=WEAK)
    login(client, EMAIL, WRONG)
    login(client, EMAIL)
    session_token = client.cookies["oto_session"]
    client.get("/api/v1/auth/me")
    reset_token = request_reset_token(auth_app, client, EMAIL)
    client.post("/api/v1/auth/logout")
    client.post(
        "/api/v1/auth/reset-password", json={"token": reset_token, "new_password": NEW_PASSWORD}
    )
    admin, _ = create_user(auth_app, "yonetici@example.com", RoleName.PLATFORM_ADMIN)
    user_id = login(client, EMAIL, NEW_PASSWORD).json()["id"]
    admin.post(f"/api/v1/admin/users/{user_id}/roles", json={"role": "mechanic"})

    output = logs.getvalue()
    assert "login_succeeded" in output
    assert "password_reset" in output
    secrets = [
        EMAIL,
        "zayif@example.com",
        "yonetici@example.com",
        PASSWORD,
        NEW_PASSWORD,
        WRONG,
        WEAK,
        session_token,
        reset_token,
        hash_token(session_token),
        hash_token(reset_token),
        "$argon2id$",
    ]
    with db_session(engine) as db:
        audit = json.dumps([entry.metadata_json for entry in db.scalars(select(AuditLog))])
    for secret in secrets:
        assert secret not in output
        assert secret not in audit


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        (f"Key (email)=({EMAIL}) already exists.", EMAIL),
        ("new_password=abc123", "abc123"),
        ("reset_token: tok-value", "tok-value"),
        ("Cookie oto_session=sess-value", "sess-value"),
        ("hash $argon2id$v=19$m=8,t=1,p=1$c2FsdA$aGFzaA stored", "c2FsdA"),
    ],
)
def test_auth_secrets_are_redacted(text: str, secret: str) -> None:
    result = redact_text(text)
    assert secret not in result
    assert MASK in result


def test_audit_metadata_is_redacted(migrated_engine: Engine) -> None:
    with db_session(migrated_engine) as db:
        entry = record_audit(
            db,
            AuditAction.LOGIN,
            actor_user_id=None,
            entity_type="user",
            entity_id=uuid.uuid4(),
            metadata={"email": EMAIL, "token": "x", "note": f"for {EMAIL}"},
        )
        assert entry.metadata_json == {"email": MASK, "token": MASK, "note": f"for {MASK}"}
