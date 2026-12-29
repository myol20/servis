import uuid
from dataclasses import dataclass
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models import DiagnosticCase, DiagnosticSuggestion, KnowledgeVersion, RoleName, Vehicle
from app.repositories.feedback import ML_POLICY_VERSION
from tests.case_helpers import CASES
from tests.helpers import create_user, db_session
from tests.knowledge_helpers import Editors
from tests.test_mechanic import OUTCOME, World
from tests.vehicle_helpers import API, make_id, model_id, variants

CONSENT = f"{API}/consents/ml-training-data"
LABELING = f"{API}/labeling"


def grant(client: TestClient) -> Any:
    return client.post(CONSENT, json={"granted": True, "policy_version": ML_POLICY_VERSION})


def label_body(outcome_id: str, fault_id: str, method: str = "diagnostic_test") -> dict[str, str]:
    return {
        "repair_outcome_id": outcome_id,
        "confirmed_fault_id": fault_id,
        "verification_method": method,
    }


def review(client: TestClient, label_id: str, decision: str = "verify") -> Any:
    return client.post(f"{LABELING}/labels/{label_id}/review", json={"decision": decision})


@dataclass
class Scenario:
    world: World
    team: Editors
    fault_id: str
    mechanic: TestClient
    assignment_id: str
    outcome_id: str

    @property
    def expert(self) -> TestClient:
        return self.team.reviewer

    def confirm(self, decision: str = "confirm") -> None:
        url = f"{self.world.owned(self.assignment_id)}/repair-outcome/decision"
        assert self.world.owner.post(url, json={"decision": decision}).status_code == 200

    def mechanic_label(self, fault_id: str | None = None) -> Any:
        return self.mechanic.post(
            f"{self.world.url}/labels", json=label_body(self.outcome_id, fault_id or self.fault_id)
        )

    def verified_label(self) -> str:
        assert grant(self.world.owner).status_code == 200
        self.confirm()
        created = self.mechanic_label()
        assert created.status_code == 201, created.text
        label_id = str(created.json()["id"])
        reviewed = review(self.expert, label_id)
        assert reviewed.status_code == 200, reviewed.text
        return label_id

    def suggestion(self) -> str:
        with db_session(self.world.engine) as db:
            version = db.scalars(
                select(KnowledgeVersion).where(
                    KnowledgeVersion.fault_id == uuid.UUID(self.fault_id)
                )
            ).one()
            row = DiagnosticSuggestion(
                case_id=uuid.UUID(self.world.case_id),
                evaluation_id=uuid.uuid4(),
                fault_id=version.fault_id,
                knowledge_version_id=version.id,
                rank=1,
                confidence_band="medium",
                explanation="SENTETİK",
                why_matched=[],
                engine_version="1.0.0+1.0.12345678",
                kb_version="kb-000001",
            )
            db.add(row)
            db.commit()
            return str(row.id)

    @property
    def suggestions_url(self) -> str:
        return f"{CASES}/{self.world.case_id}/suggestions"


def scenario(world: World, **outcome: Any) -> Scenario:
    author, author_id = create_user(world.app, "yazar@example.com", RoleName.TECHNICAL_EDITOR)
    reviewer, reviewer_id = create_user(
        world.app, "inceleyen@example.com", RoleName.TECHNICAL_EDITOR, ip="192.0.2.11"
    )
    make = make_id(author)
    model = model_id(author, make)
    variant = next(v for v in variants(author, model, 2020) if v["engine_code"] == "SNT-100")
    team = Editors(world.app, author, author_id, reviewer, reviewer_id, make, model, variant)
    fault_id = team.published()
    with db_session(world.engine) as db:
        case = db.get(DiagnosticCase, uuid.UUID(world.case_id))
        assert case is not None
        vehicle = db.get(Vehicle, case.vehicle_id)
        assert vehicle is not None
        vehicle.variant_id = uuid.UUID(variant["id"])
        db.commit()
    mechanic, assignment_id = world.working()
    body = {**OUTCOME, "confirmed_fault_id": fault_id, **outcome}
    created = mechanic.post(f"{world.url}/repair-outcome", json=body)
    assert created.status_code == 201, created.text
    return Scenario(world, team, fault_id, mechanic, assignment_id, created.json()["id"])
