from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.errors import AppError


def _assert_error_shape(body: dict[str, str], code: str, request_id: str) -> None:
    assert set(body) == {"code", "message", "request_id"}
    assert body["code"] == code
    assert body["message"]
    assert body["request_id"] == request_id


def test_request_id_generated_for_every_request(client: TestClient) -> None:
    first = client.get("/api/v1/health").headers["X-Request-ID"]
    second = client.get("/api/v1/health").headers["X-Request-ID"]
    assert first and second and first != second


def test_valid_incoming_request_id_is_kept(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"X-Request-ID": "test-request-0001"})
    assert response.headers["X-Request-ID"] == "test-request-0001"


def test_invalid_incoming_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"X-Request-ID": "bad id!"})
    assert response.headers["X-Request-ID"] != "bad id!"


def test_not_found_uses_error_format(client: TestClient) -> None:
    response = client.get("/api/v1/missing")
    assert response.status_code == 404
    _assert_error_shape(response.json(), "not_found", response.headers["X-Request-ID"])


def test_method_not_allowed_uses_error_format(client: TestClient) -> None:
    response = client.post("/api/v1/health")
    assert response.status_code == 405
    _assert_error_shape(response.json(), "method_not_allowed", response.headers["X-Request-ID"])


def test_validation_error_does_not_echo_input(app: FastAPI, client: TestClient) -> None:
    @app.get("/test/validate")
    def validate(count: int) -> dict[str, int]:
        return {"count": count}

    response = client.get("/test/validate", params={"count": "gizli-deger"})
    assert response.status_code == 422
    _assert_error_shape(response.json(), "validation_error", response.headers["X-Request-ID"])
    assert "gizli-deger" not in response.text


def test_app_error_uses_error_format(app: FastAPI, client: TestClient) -> None:
    @app.get("/test/app-error")
    def fail() -> None:
        raise AppError("conflict_example", "Örnek çakışma.", 409)

    response = client.get("/test/app-error")
    assert response.status_code == 409
    _assert_error_shape(response.json(), "conflict_example", response.headers["X-Request-ID"])


def test_unhandled_exception_uses_error_format(app: FastAPI, client: TestClient) -> None:
    @app.get("/test/boom")
    def boom() -> None:
        raise RuntimeError("internal detail")

    response = client.get("/test/boom")
    assert response.status_code == 500
    _assert_error_shape(response.json(), "internal_error", response.headers["X-Request-ID"])
    assert "internal detail" not in response.text
