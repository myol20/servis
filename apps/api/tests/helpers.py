import re
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.models import AuditLog, Role, RoleName, User, UserRole
from app.services.email import InMemoryEmailSender

PASSWORD = "Sentetik-Parola-2026"  # pragma: allowlist secret
NEW_PASSWORD = "Yeni-Sentetik-Parola-77"  # pragma: allowlist secret


@contextmanager
def db_session(engine: Engine) -> Iterator[Session]:
    with Session(engine, expire_on_commit=False) as db:
        yield db


def new_client(app: FastAPI, ip: str = "192.0.2.10") -> TestClient:
    # HTTPS so that the Secure session cookie is sent back.
    return TestClient(app, base_url="https://testserver", client=(ip, 50000))


def register(client: TestClient, email: str, password: str = PASSWORD, **extra: Any) -> Any:
    body = {"name": "Sentetik Kullanıcı", "email": email, "password": password, **extra}
    return client.post("/api/v1/auth/register", json=body)


def login(client: TestClient, email: str, password: str = PASSWORD) -> Any:
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def create_user(
    app: FastAPI, email: str, *roles: RoleName, ip: str = "192.0.2.10"
) -> tuple[TestClient, uuid.UUID]:
    client = new_client(app, ip)
    assert register(client, email).status_code == 202
    with db_session(app.state.engine) as db:
        user = db.scalars(select(User).where(User.email == email)).one()
        for role in roles:
            row = db.scalars(select(Role).where(Role.name == role.value)).one()
            user.user_roles.append(UserRole(role=row))
        db.commit()
        user_id = user.id
    assert login(client, email).status_code == 200
    return client, user_id


def audit_entries(engine: Engine, action: str) -> list[AuditLog]:
    with db_session(engine) as db:
        return list(db.scalars(select(AuditLog).where(AuditLog.action == action)))


def outbox(app: FastAPI) -> InMemoryEmailSender:
    sender = app.state.email_sender
    assert isinstance(sender, InMemoryEmailSender)
    return sender


def request_reset_token(app: FastAPI, client: TestClient, email: str) -> str:
    response = client.post("/api/v1/auth/forgot-password", json={"email": email})
    assert response.status_code == 202
    match = re.search(r"#token=([\w-]+)", outbox(app).outbox[-1].body)
    assert match is not None
    return match.group(1)


def error_of(response: Any) -> tuple[int, str, str]:
    body = response.json()
    return response.status_code, body["code"], body["message"]
