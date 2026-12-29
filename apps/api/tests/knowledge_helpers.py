import uuid
from dataclasses import dataclass
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.models import RoleName
from tests.helpers import create_user
from tests.vehicle_helpers import API, make_id, model_id, seed, variants

KB = f"{API}/admin/knowledge-base"
FAULTS = f"{KB}/faults"


@dataclass
class Editors:
    app: FastAPI
    author: TestClient
    author_id: uuid.UUID
    reviewer: TestClient
    reviewer_id: uuid.UUID
    make: str
    model: str
    variant: dict[str, Any]

    def payload(self, **overrides: Any) -> dict[str, Any]:
        body: dict[str, Any] = {
            "title": "SENTETİK Test Kaydı",
            "description": "SENTETİK yer tutucu açıklama.",
            "severity": "medium",
            "evidence_level": "medium",
            "verification_steps": ["SENTETİK doğrulama"],
            "safe_user_actions": ["SENTETİK kullanıcı adımı"],
            "professional_actions": ["SENTETİK uzman adımı"],
            "is_synthetic": True,
            "scopes": [{"make_id": self.make, "model_id": self.model, "engine_code": "SNT-100"}],
            "symptoms": [{"code": "interior_rattle", "is_primary": True}],
            "sources": [source()],
        }
        body.update(overrides)
        return body

    def create(self, **overrides: Any) -> str:
        response = self.author.post(FAULTS, json=self.payload(**overrides))
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    def approve(self, fault_id: str) -> None:
        assert self.author.post(f"{FAULTS}/{fault_id}/submit-review").status_code == 200
        response = self.reviewer.post(f"{FAULTS}/{fault_id}/review", json={"decision": "approved"})
        assert response.status_code == 200, response.text

    def published(self, **overrides: Any) -> str:
        fault_id = self.create(**overrides)
        self.approve(fault_id)
        response = self.author.post(f"{FAULTS}/{fault_id}/publish")
        assert response.status_code == 200, response.text
        return fault_id

    def match(self, *symptoms: str) -> dict[str, Any]:
        response = self.author.post(
            f"{KB}/match", json={"variant_id": self.variant["id"], "symptoms": list(symptoms)}
        )
        assert response.status_code == 200, response.text
        result: dict[str, Any] = response.json()
        return result


def source(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "source_name": "SENTETİK Kaynak",
        "source_type": "synthetic",
        "source_url": "https://example.com/sentetik",
        "published_at": "2026-01-01",
        "accessed_at": "2026-01-02",
        "license_notes": "SENTETİK lisans notu",
        "usage_scope": "Yalnızca test",
    }
    body.update(overrides)
    return body


def editors(app: FastAPI) -> Editors:
    seed(app)
    author, author_id = create_user(app, "yazar@example.com", RoleName.TECHNICAL_EDITOR)
    reviewer, reviewer_id = create_user(
        app, "inceleyen@example.com", RoleName.TECHNICAL_EDITOR, ip="192.0.2.11"
    )
    make = make_id(author)
    model = model_id(author, make)
    variant = next(v for v in variants(author, model, 2020) if v["engine_code"] == "SNT-100")
    return Editors(app, author, author_id, reviewer, reviewer_id, make, model, variant)
