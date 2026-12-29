from datetime import timedelta

import pytest
from fastapi import FastAPI
from pydantic import ValidationError
from sqlalchemy import Engine, func, select

from app.core.config import Settings
from app.core.errors import AppError
from app.core.rate_limit import Limit, RateLimiter
from app.core.security import hash_token
from app.models import AuthSession, PasswordResetToken, User
from app.models.base import utcnow
from tests.helpers import (
    NEW_PASSWORD,
    PASSWORD,
    audit_entries,
    create_user,
    db_session,
    error_of,
    login,
    new_client,
    outbox,
    register,
    request_reset_token,
)

EMAIL = "sentetik.a@example.com"


def test_register_stores_argon2id_hash_and_default_role(auth_app: FastAPI, engine: Engine) -> None:
    client = new_client(auth_app)
    assert register(client, "  Sentetik.A@Example.com ").status_code == 202
    with db_session(engine) as db:
        user = db.scalars(select(User)).one()
        assert user.email == EMAIL
        assert user.password_hash.startswith("$argon2id$")
        assert PASSWORD not in user.password_hash
        assert user.roles == {"vehicle_owner"}


def test_duplicate_registration_does_not_reveal_existing_account(
    auth_app: FastAPI, engine: Engine
) -> None:
    client = new_client(auth_app)
    first = register(client, EMAIL)
    second = register(client, EMAIL.upper(), password=NEW_PASSWORD)

    assert second.status_code == first.status_code == 202
    assert second.json() == first.json()
    assert "set-cookie" not in second.headers
    assert EMAIL not in second.text
    with db_session(engine) as db:
        assert db.scalar(select(func.count()).select_from(User)) == 1
    # The original password is untouched and the owner is informed.
    assert login(client, EMAIL, NEW_PASSWORD).status_code == 401
    assert login(client, EMAIL).status_code == 200
    assert outbox(auth_app).outbox[-1].to == EMAIL


@pytest.mark.parametrize(
    "password", ["kisa", "aaaaaaaaaaaaaaaa", "password1234", "sentetik.a-uzun-parola"]
)
def test_weak_passwords_are_rejected(auth_app: FastAPI, password: str) -> None:
    response = register(new_client(auth_app), EMAIL, password=password)
    assert response.status_code == 422
    assert response.json()["code"] == "weak_password"
    assert password not in response.text


def test_login_sets_hardened_cookie_and_stores_only_hash(auth_app: FastAPI, engine: Engine) -> None:
    client = new_client(auth_app)
    register(client, EMAIL)
    response = login(client, EMAIL)
    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=lax" in cookie

    token = client.cookies["oto_session"]
    assert token not in response.text
    with db_session(engine) as db:
        session = db.scalars(select(AuthSession)).one()
        assert session.token_hash == hash_token(token)
    assert client.get("/api/v1/auth/me").json()["email"] == EMAIL


def test_login_failure_is_identical_for_unknown_and_known_accounts(auth_app: FastAPI) -> None:
    client = new_client(auth_app)
    register(client, EMAIL)
    known = login(client, EMAIL, "yanlis-parola-000")
    unknown = login(client, "yok@example.com", "yanlis-parola-000")
    assert known.status_code == 401
    assert error_of(known) == error_of(unknown)


def test_repeated_failed_logins_trigger_rate_limit(auth_app: FastAPI, settings: Settings) -> None:
    client = new_client(auth_app)
    register(client, EMAIL)
    for _ in range(settings.login_max_failures_per_pair):
        assert login(client, EMAIL, "yanlis-parola-000").status_code == 401

    blocked = login(client, EMAIL)
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "too_many_requests"
    assert int(blocked.headers["Retry-After"]) > 0
    # Another account from the same IP is still served.
    assert login(client, "baska@example.com", "yanlis-parola-000").status_code == 401


def test_rate_limit_applies_equally_to_unknown_accounts(
    auth_app: FastAPI, settings: Settings
) -> None:
    client = new_client(auth_app)
    for _ in range(settings.login_max_failures_per_pair):
        assert login(client, "yok@example.com", "yanlis-parola-000").status_code == 401
    assert login(client, "yok@example.com", "yanlis-parola-000").status_code == 429


def test_account_limit_holds_across_ip_addresses(auth_app: FastAPI, settings: Settings) -> None:
    for index in range(settings.login_max_failures_per_account):
        client = new_client(auth_app, f"198.51.100.{index + 1}")
        assert login(client, EMAIL, "yanlis-parola-000").status_code == 401
    assert login(new_client(auth_app, "203.0.113.1"), EMAIL).status_code == 429


def test_ip_limit_holds_across_accounts(auth_app: FastAPI, settings: Settings) -> None:
    client = new_client(auth_app)
    for index in range(settings.login_max_failures_per_ip):
        assert login(client, f"kullanici{index}@example.com").status_code == 401
    assert login(client, "son@example.com").status_code == 429


def test_successful_login_clears_failures(auth_app: FastAPI, settings: Settings) -> None:
    client = new_client(auth_app)
    register(client, EMAIL)
    for _ in range(2):
        for _ in range(settings.login_max_failures_per_pair - 1):
            assert login(client, EMAIL, "yanlis-parola-000").status_code == 401
        assert login(client, EMAIL).status_code == 200


def test_rate_limiter_window_expires() -> None:
    now = [0.0]
    limiter = RateLimiter(60, clock=lambda: now[0])
    limit = Limit("scope", "subject", 1)
    limiter.consume(limit)
    with pytest.raises(AppError):
        limiter.consume(limit)
    now[0] = 60.0
    limiter.consume(limit)


def test_logout_revokes_session(auth_app: FastAPI, engine: Engine) -> None:
    client, user_id = create_user(auth_app, EMAIL)
    token = client.cookies["oto_session"]
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401

    replay = new_client(auth_app)
    replay.cookies.set("oto_session", token)
    assert replay.get("/api/v1/auth/me").status_code == 401
    assert [e.actor_user_id for e in audit_entries(engine, "auth.login")] == [user_id]
    assert [e.actor_user_id for e in audit_entries(engine, "auth.logout")] == [user_id]


@pytest.mark.parametrize("field", ["expires_at", "last_seen_at"])
def test_expired_or_idle_session_is_rejected(auth_app: FastAPI, engine: Engine, field: str) -> None:
    client, _ = create_user(auth_app, EMAIL)
    with db_session(engine) as db:
        session = db.scalars(select(AuthSession)).one()
        setattr(session, field, utcnow() - timedelta(days=1))
        db.commit()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_logout_requires_session(auth_app: FastAPI) -> None:
    assert new_client(auth_app).post("/api/v1/auth/logout").status_code == 401


def test_forgot_password_does_not_reveal_accounts(auth_app: FastAPI, engine: Engine) -> None:
    client = new_client(auth_app)
    register(client, EMAIL)
    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "yok@example.com"})
    known = client.post("/api/v1/auth/forgot-password", json={"email": EMAIL})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert [m.to for m in outbox(auth_app).outbox] == [EMAIL]
    with db_session(engine) as db:
        stored = db.scalars(select(PasswordResetToken)).one()
        assert len(stored.token_hash) == 64
        assert stored.token_hash not in outbox(auth_app).outbox[0].body


def test_reset_password_is_single_use_and_revokes_sessions(
    auth_app: FastAPI, engine: Engine
) -> None:
    client, user_id = create_user(auth_app, EMAIL)
    token = request_reset_token(auth_app, client, EMAIL)
    with db_session(engine) as db:
        assert db.scalars(select(PasswordResetToken)).one().token_hash == hash_token(token)

    anonymous = new_client(auth_app)
    body = {"token": token, "new_password": NEW_PASSWORD}
    assert anonymous.post("/api/v1/auth/reset-password", json=body).status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401

    reused = anonymous.post(
        "/api/v1/auth/reset-password", json={"token": token, "new_password": PASSWORD}
    )
    assert reused.status_code == 400
    assert reused.json()["code"] == "invalid_reset_token"
    assert login(anonymous, EMAIL).status_code == 401
    assert login(anonymous, EMAIL, NEW_PASSWORD).status_code == 200
    assert [e.entity_id for e in audit_entries(engine, "auth.password_reset")] == [user_id]


def test_expired_reset_token_is_rejected(auth_app: FastAPI, engine: Engine) -> None:
    client, _ = create_user(auth_app, EMAIL)
    token = request_reset_token(auth_app, client, EMAIL)
    with db_session(engine) as db:
        db.scalars(select(PasswordResetToken)).one().expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    response = client.post(
        "/api/v1/auth/reset-password", json={"token": token, "new_password": NEW_PASSWORD}
    )
    assert response.status_code == 400
    assert response.json()["code"] == "invalid_reset_token"
    assert login(new_client(auth_app), EMAIL).status_code == 200


def test_new_reset_request_invalidates_previous_token(auth_app: FastAPI) -> None:
    client, _ = create_user(auth_app, EMAIL)
    old = request_reset_token(auth_app, client, EMAIL)
    request_reset_token(auth_app, client, EMAIL)
    response = client.post(
        "/api/v1/auth/reset-password", json={"token": old, "new_password": NEW_PASSWORD}
    )
    assert response.status_code == 400


def test_weak_new_password_keeps_reset_token_usable(auth_app: FastAPI) -> None:
    client, _ = create_user(auth_app, EMAIL)
    token = request_reset_token(auth_app, client, EMAIL)
    url = "/api/v1/auth/reset-password"
    weak = "kisa"
    assert client.post(url, json={"token": token, "new_password": weak}).status_code == 422
    assert client.post(url, json={"token": token, "new_password": NEW_PASSWORD}).status_code == 204


def test_cross_origin_state_change_is_rejected(auth_app: FastAPI) -> None:
    client, _ = create_user(auth_app, EMAIL)
    response = client.post("/api/v1/auth/logout", headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
    assert response.json()["code"] == "csrf_rejected"
    allowed = client.post("/api/v1/auth/logout", headers={"Origin": "http://localhost:3000"})
    assert allowed.status_code == 204


def test_production_settings_reject_insecure_defaults() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, environment="production", session_cookie_secure=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, environment="production", argon2_memory_cost=8)
