import uuid
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.core.config import Settings
from app.core.errors import AppError
from app.fixtures.seed_knowledge import seed_synthetic_knowledge, synthetic_knowledge
from app.knowledge.content import build_content, content_hash
from app.knowledge.gate import content_issues
from app.models import (
    FaultKnowledge,
    KbRelease,
    KnowledgeReview,
    KnowledgeSource,
    KnowledgeVersion,
    RoleName,
    User,
)
from app.models.knowledge import SYNTHETIC_PREFIX, ImmutableRecordError
from app.repositories.knowledge import KnowledgeRepository
from app.services.knowledge import KnowledgeService
from app.triage.rules import default_rules
from tests.helpers import audit_entries, create_user, db_session, error_of, new_client
from tests.vehicle_helpers import API, count, make_id, model_id, seed, variants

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


@pytest.fixture
def kb(auth_app: FastAPI) -> Editors:
    seed(auth_app)
    author, author_id = create_user(auth_app, "yazar@example.com", RoleName.TECHNICAL_EDITOR)
    reviewer, reviewer_id = create_user(
        auth_app, "inceleyen@example.com", RoleName.TECHNICAL_EDITOR, ip="192.0.2.11"
    )
    make = make_id(author)
    model = model_id(author, make)
    variant = next(v for v in variants(author, model, 2020) if v["engine_code"] == "SNT-100")
    return Editors(auth_app, author, author_id, reviewer, reviewer_id, make, model, variant)


def _force_approved(kb: Editors, fault_id: str) -> None:
    """Bypasses the earlier workflow steps so the publish gate itself is exercised."""
    with db_session(kb.app.state.engine) as db:
        repo = KnowledgeRepository(db)
        fault = repo.get(uuid.UUID(fault_id))
        assert fault is not None
        content = build_content(
            fault, repo.scopes(fault.id), repo.links(fault.id), repo.sources(fault.id)
        )
        fault.review_status = "approved"
        db.add(
            KnowledgeReview(
                fault_id=fault.id,
                revision=fault.revision,
                reviewer_user_id=kb.reviewer_id,
                decision="approved",
                content_hash=content_hash(content),
            )
        )
        db.commit()


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"sources": []}, "source_required"),
        ({"sources": [source(source_type="forum_or_social")]}, "forum_only_source"),
        (
            {
                "sources": [
                    source(source_type="forum_or_social"),
                    source(source_type="forum_or_social", source_name="SENTETİK Forum 2"),
                ]
            },
            "forum_only_source",
        ),
        ({"scopes": []}, "scope_required"),
        ({"symptoms": []}, "symptom_required"),
        ({"evidence_level": None}, "evidence_level_required"),
        ({"verification_steps": []}, "verification_required"),
        ({"severity": "critical"}, "critical_user_actions"),
        ({"symptoms": [{"code": "brake_noise"}]}, "critical_user_actions"),
    ],
)
def test_publish_gate_blocks_incomplete_records(
    kb: Editors, overrides: dict[str, Any], code: str
) -> None:
    fault_id = kb.create(**overrides)
    assert error_of(kb.author.post(f"{FAULTS}/{fault_id}/submit-review"))[:2] == (422, code)

    _force_approved(kb, fault_id)
    gate = kb.author.get(f"{FAULTS}/{fault_id}/publish-gate").json()
    assert gate["publishable"] is False
    assert code in {issue["code"] for issue in gate["issues"]}
    assert error_of(kb.author.post(f"{FAULTS}/{fault_id}/publish"))[:2] == (422, code)
    assert count(kb.app.state.engine, KnowledgeVersion) == 0
    assert count(kb.app.state.engine, KbRelease) == 0


@pytest.mark.parametrize("license_notes", [None, "", "   "])
def test_source_without_license_is_rejected(kb: Editors, license_notes: str | None) -> None:
    body = source(license_notes=license_notes)
    if license_notes is None:
        del body["license_notes"]
    response = kb.author.post(FAULTS, json=kb.payload(sources=[body]))
    assert error_of(response)[:2] == (422, "validation_error")


def test_license_is_enforced_by_database_and_publish_gate(kb: Editors) -> None:
    fault_id = uuid.UUID(kb.create())
    engine = kb.app.state.engine
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(update(KnowledgeSource).values(license_notes="  "))

    with db_session(engine) as db:
        repo = KnowledgeRepository(db)
        fault = repo.get(fault_id)
        assert fault is not None
        content = build_content(
            fault, repo.scopes(fault_id), repo.links(fault_id), repo.sources(fault_id)
        )
    content["sources"][0]["license_notes"] = ""
    issues = content_issues(
        content,
        allow_synthetic=True,
        known_symptoms={"interior_rattle"},
        critical_symptoms=set(),
    )
    assert [issue.code for issue in issues] == ["license_required"]


def test_foreign_source_needs_market_verification(kb: Editors) -> None:
    foreign = source(source_type="public_foreign")
    fault_id = kb.create(title="Test Kaydı", is_synthetic=False, sources=[foreign])
    assert error_of(kb.author.post(f"{FAULTS}/{fault_id}/submit-review"))[:2] == (
        422,
        "foreign_source_unverified",
    )
    verified = source(source_type="public_foreign", market_match_verified=True)
    assert kb.author.patch(f"{FAULTS}/{fault_id}", json={"sources": [verified]}).status_code == 200
    assert kb.author.post(f"{FAULTS}/{fault_id}/submit-review").status_code == 200


def test_scope_must_cover_a_catalog_variant(kb: Editors) -> None:
    scope = {"make_id": kb.make, "model_id": kb.model, "engine_code": "YOK-000"}
    fault_id = kb.create(scopes=[scope])
    assert error_of(kb.author.post(f"{FAULTS}/{fault_id}/submit-review"))[:2] == (
        422,
        "scope_matches_no_variant",
    )
    other = make_id(kb.author, "Sentetik Marka B")
    response = kb.author.post(
        FAULTS, json=kb.payload(scopes=[{"make_id": other, "model_id": kb.model}])
    )
    assert error_of(response)[:2] == (422, "model_make_mismatch")


def test_author_cannot_approve_own_record(kb: Editors) -> None:
    fault_id = kb.create()
    assert kb.author.post(f"{FAULTS}/{fault_id}/submit-review").status_code == 200
    response = kb.author.post(f"{FAULTS}/{fault_id}/review", json={"decision": "approved"})
    assert error_of(response)[:2] == (403, "self_approval")
    assert kb.author.get(f"{FAULTS}/{fault_id}").json()["review_status"] == "in_review"


def test_contributor_cannot_approve_record(kb: Editors) -> None:
    fault_id = kb.create()
    edited = kb.reviewer.patch(f"{FAULTS}/{fault_id}", json={"description": "SENTETİK yeni"})
    assert edited.status_code == 200
    assert kb.author.post(f"{FAULTS}/{fault_id}/submit-review").status_code == 200
    response = kb.reviewer.post(f"{FAULTS}/{fault_id}/review", json={"decision": "approved"})
    assert error_of(response)[:2] == (403, "self_approval")


def test_publish_rechecks_reviewer_role_and_content(kb: Editors) -> None:
    fault_id = kb.create()
    kb.approve(fault_id)
    engine = kb.app.state.engine
    with engine.begin() as connection:
        connection.execute(update(FaultKnowledge).values(description="SENTETİK değişti"))
    assert error_of(kb.author.post(f"{FAULTS}/{fault_id}/publish"))[:2] == (422, "approval_stale")

    second = kb.create()
    kb.approve(second)
    with db_session(engine) as db:
        reviewer = db.get(User, kb.reviewer_id)
        assert reviewer is not None
        reviewer.user_roles = [
            link for link in reviewer.user_roles if link.role.name != "technical_editor"
        ]
        db.commit()
    assert error_of(kb.author.post(f"{FAULTS}/{second}/publish"))[:2] == (
        422,
        "reviewer_not_authorized",
    )


def test_roles(kb: Editors) -> None:
    owner, _ = create_user(kb.app, "sahip@example.com", ip="192.0.2.12")
    admin, _ = create_user(kb.app, "admin@example.com", RoleName.PLATFORM_ADMIN, ip="192.0.2.13")
    assert new_client(kb.app).get(FAULTS).status_code == 401
    assert owner.get(FAULTS).status_code == 403
    assert owner.post(FAULTS, json=kb.payload()).status_code == 403

    created = admin.post(FAULTS, json=kb.payload())
    assert created.status_code == 201
    fault_id = created.json()["id"]
    assert admin.post(f"{FAULTS}/{fault_id}/submit-review").status_code == 200
    response = admin.post(f"{FAULTS}/{fault_id}/review", json={"decision": "approved"})
    assert response.status_code == 403
    approved = kb.reviewer.post(f"{FAULTS}/{fault_id}/review", json={"decision": "approved"})
    assert approved.status_code == 200
    assert admin.post(f"{FAULTS}/{fault_id}/publish", json={"notes": "SENTETİK"}).status_code == 200


def test_crud_and_changes_requested(kb: Editors) -> None:
    fault_id = kb.create()
    updated = kb.author.patch(
        f"{FAULTS}/{fault_id}",
        json={"symptoms": [{"code": "interior_rattle", "when": "idle"}], "fault_codes": ["snt-1"]},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["symptoms"][0]["when"] == "idle"
    assert updated.json()["fault_codes"] == ["SNT-1"]
    assert kb.author.get(FAULTS, params={"review_status": "draft"}).json()["total"] == 1

    assert error_of(kb.author.post(f"{FAULTS}/{fault_id}/publish"))[:2] == (
        409,
        "invalid_transition",
    )
    assert kb.author.post(f"{FAULTS}/{fault_id}/submit-review").status_code == 200
    locked = kb.author.patch(f"{FAULTS}/{fault_id}", json={"title": "SENTETİK X"})
    assert error_of(locked)[:2] == (409, "not_editable")
    review = f"{FAULTS}/{fault_id}/review"
    assert kb.reviewer.post(review, json={"decision": "changes_requested"}).status_code == 422
    returned = kb.reviewer.post(
        review, json={"decision": "changes_requested", "notes": "SENTETİK not"}
    )
    assert returned.json()["review_status"] == "draft"
    assert len(kb.author.get(f"{FAULTS}/{fault_id}/reviews").json()) == 1

    assert kb.author.delete(f"{FAULTS}/{fault_id}").status_code == 204
    assert kb.author.get(f"{FAULTS}/{fault_id}").status_code == 404
    assert count(kb.app.state.engine, KnowledgeSource) == 0


def test_published_version_is_immutable_and_new_draft_is_opened(kb: Editors) -> None:
    fault_id = kb.published()
    url = f"{FAULTS}/{fault_id}"
    original = kb.author.get(f"{url}/versions").json()
    assert len(original) == 1
    assert original[0]["kb_version"] == "kb-000001"
    assert original[0]["approved_by_user_id"] == str(kb.reviewer_id)

    for response in (
        kb.author.patch(url, json={"description": "SENTETİK değişti"}),
        kb.author.delete(url),
    ):
        assert error_of(response)[:2] == (409, "published_version_immutable")

    draft = kb.author.post(f"{url}/new-draft").json()
    assert (draft["review_status"], draft["revision"], draft["active_revision"]) == ("draft", 2, 1)
    edited = kb.author.patch(url, json={"title": "SENTETİK İkinci Sürüm", "sources": [source()]})
    assert edited.status_code == 200
    assert kb.author.get(f"{url}/versions").json() == original
    assert kb.match("interior_rattle")["candidates"][0]["title"] == "SENTETİK Test Kaydı"

    kb.approve(fault_id)
    assert kb.author.post(f"{url}/publish").status_code == 200
    newest, oldest = kb.author.get(f"{url}/versions").json()
    assert newest["is_active"] and newest["kb_version"] == "kb-000002"
    assert oldest == {**original[0], "is_active": False}
    assert kb.match("interior_rattle")["candidates"][0]["title"] == "SENTETİK İkinci Sürüm"


def test_database_rejects_changes_to_published_records(kb: Editors) -> None:
    kb.published()
    engine = kb.app.state.engine
    statements = [
        update(KnowledgeVersion).values(content_hash="x"),
        delete(KnowledgeVersion),
        update(KbRelease).values(notes="x"),
        delete(KbRelease),
    ]
    for statement in statements:
        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(statement)
    with db_session(engine) as db:
        version = db.scalars(select(KnowledgeVersion)).one()
        version.content_hash = "x"
        with pytest.raises(ImmutableRecordError):
            db.flush()


def test_deprecated_record_is_not_used_by_engine(kb: Editors) -> None:
    fault_id = kb.published()
    other = kb.published(title="SENTETİK Diğer Kayıt")
    assert {c["fault_id"] for c in kb.match("interior_rattle")["candidates"]} == {fault_id, other}

    response = kb.author.post(f"{FAULTS}/{fault_id}/deprecate", json={"reason": "SENTETİK"})
    assert response.status_code == 200
    assert response.json()["review_status"] == "deprecated"
    result = kb.match("interior_rattle")
    assert [c["fault_id"] for c in result["candidates"]] == [other]
    assert result["kb_version"] == "kb-000003"

    with db_session(kb.app.state.engine) as db:
        service = KnowledgeService(db, kb.app.state.settings, default_rules())
        assert [str(v.fault_id) for v in service.live_versions()] == [other]

    # Reopening a deprecated record does not bring it back before a new publication.
    assert kb.author.post(f"{FAULTS}/{fault_id}/new-draft").status_code == 200
    assert [c["fault_id"] for c in kb.match("interior_rattle")["candidates"]] == [other]

    # A live version can be withdrawn while its successor is still a draft.
    assert kb.author.post(f"{FAULTS}/{other}/new-draft").status_code == 200
    withdrawn = kb.author.post(f"{FAULTS}/{other}/deprecate", json={"reason": "SENTETİK"})
    assert withdrawn.status_code == 200
    assert kb.match("interior_rattle")["status"] == "no_published_knowledge"
    releases = kb.author.get(f"{KB}/releases").json()
    assert [r["action"] for r in releases["items"]] == [
        "deprecate",
        "deprecate",
        "publish",
        "publish",
    ]
    assert len(audit_entries(kb.app.state.engine, "knowledge.deprecated")) == 2


def test_matching_is_explainable_and_reports_missing_data(kb: Editors) -> None:
    assert kb.match("interior_rattle")["status"] == "no_published_knowledge"
    assert kb.match()["status"] == "missing_input"
    kb.published()
    result = kb.match("interior_rattle")
    assert result["status"] == "matched"
    [candidate] = result["candidates"]
    rules = {reason["rule"] for reason in candidate["why_matched"]}
    assert {"scope.model", "scope.engine_code", "symptom.interior_rattle"} <= rules
    assert candidate["source_ids"]
    assert not any("probab" in key or "percent" in key for key in candidate)

    missing = kb.match("ac_not_working")
    assert missing["status"] == "no_match" and missing["candidates"] == []
    assert "bulunamadı" in missing["message"]

    other_engine = next(
        v for v in variants(kb.author, kb.model, 2020) if v["engine_code"] == "SNT-200"
    )
    response = kb.author.post(
        f"{KB}/match", json={"variant_id": other_engine["id"], "symptoms": ["interior_rattle"]}
    )
    assert response.json()["status"] == "no_match"


def test_synthetic_records_are_blocked_outside_development(kb: Editors) -> None:
    kb.published()
    fault_id = uuid.UUID(kb.create())
    production = Settings(_env_file=None, environment="production")
    with db_session(kb.app.state.engine) as db:
        service = KnowledgeService(db, production, default_rules())
        author = db.get(User, kb.author_id)
        assert author is not None
        assert service.live_versions() == []
        with pytest.raises(AppError) as caught:
            service.submit_review(author, fault_id)
        assert caught.value.code == "synthetic_not_allowed"
        with pytest.raises(RuntimeError):
            seed_synthetic_knowledge(db, production)


def test_synthetic_fixture_is_published_idempotently(auth_app: FastAPI) -> None:
    rows = synthetic_knowledge()
    assert len(rows) >= 5
    for row in rows:
        assert row["title"].startswith(SYNTHETIC_PREFIX)
        assert all(s["source_name"].startswith(SYNTHETIC_PREFIX) for s in row["sources"])
    with db_session(auth_app.state.engine) as db:
        assert seed_synthetic_knowledge(db, auth_app.state.settings) == len(rows)
        assert seed_synthetic_knowledge(db, auth_app.state.settings) == 0
        service = KnowledgeService(db, auth_app.state.settings, default_rules())
        assert len(service.live_versions()) == len(rows)
        assert {u.status for u in db.scalars(select(User))} == {"suspended"}
