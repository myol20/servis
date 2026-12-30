"""Loads and publishes the synthetic knowledge base in a development database."""

import json
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import build_engine
from app.core.security import PasswordHasher, generate_token
from app.fixtures.seed import seed_synthetic_catalog
from app.models import FaultKnowledge, Role, RoleName, User, UserRole, UserStatus, VehicleMake
from app.models.enums import ReviewDecision
from app.repositories.vehicle import CatalogRepository
from app.schemas.knowledge import FaultCreate, ReviewRequest
from app.services.knowledge import KnowledgeService
from app.triage.rules import default_rules

SYNTHETIC_KNOWLEDGE = Path(__file__).with_name("synthetic_knowledge.json")
AUTHOR_EMAIL = "sentetik-yazar@example.invalid"
REVIEWER_EMAIL = "sentetik-inceleyen@example.invalid"


def synthetic_knowledge() -> list[dict[str, Any]]:
    faults: list[dict[str, Any]] = json.loads(SYNTHETIC_KNOWLEDGE.read_text(encoding="utf-8"))[
        "faults"
    ]
    return faults


def synthetic_account(
    db: Session, settings: Settings, email: str, name: str, role_name: RoleName
) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        role = db.scalars(select(Role).where(Role.name == role_name.value)).one()
        # Nobody knows this password; the account only gives synthetic records an author.
        user = User(
            name=name,
            email=email,
            password_hash=PasswordHasher(settings).hash(generate_token()),
            user_roles=[UserRole(role=role)],
        )
        db.add(user)
    user.status = UserStatus.ACTIVE.value
    db.commit()
    return user


def _payload(db: Session, row: dict[str, Any]) -> FaultCreate:
    values = dict(row)
    scope = dict(values.pop("scope"))
    make_name, model_name = scope.pop("make"), scope.pop("model")
    make = db.scalars(select(VehicleMake).where(VehicleMake.name == make_name)).one()
    model = next(m for m in CatalogRepository(db).models_of(make.id) if m.name == model_name)
    return FaultCreate.model_validate(
        {
            **values,
            "is_synthetic": True,
            "scopes": [{"make_id": make.id, "model_id": model.id, **scope}],
        }
    )


def seed_synthetic_knowledge(db: Session, settings: Settings) -> int:
    if settings.environment not in {"development", "test"}:
        raise RuntimeError("Synthetic knowledge can only be loaded in development or test")
    seed_synthetic_catalog(db, settings)
    return publish_synthetic(db, settings, synthetic_knowledge())


def publish_synthetic(db: Session, settings: Settings, rows: list[dict[str, Any]]) -> int:
    """Publish the rows whose title is not stored yet through the normal review steps."""
    if not settings.is_development:
        raise RuntimeError("Synthetic knowledge can only be loaded in development or test")
    existing = set(db.scalars(select(FaultKnowledge.title).where(FaultKnowledge.is_synthetic)))
    pending = [row for row in rows if row["title"] not in existing]
    if not pending:
        return 0
    role = RoleName.TECHNICAL_EDITOR
    author = synthetic_account(db, settings, AUTHOR_EMAIL, "SENTETİK Yazar", role)
    reviewer = synthetic_account(db, settings, REVIEWER_EMAIL, "SENTETİK İnceleyen", role)
    service = KnowledgeService(db, settings, default_rules())
    approval = ReviewRequest(decision=ReviewDecision.APPROVED, notes="SENTETİK onay")
    try:
        for row in pending:
            fault = service.create(author, _payload(db, row))
            service.submit_review(author, fault.id)
            service.review(reviewer, fault.id, approval)
            service.publish(author, fault.id, "SENTETİK yayın")
    finally:
        db.rollback()
        for user in (author, reviewer):
            user.status = UserStatus.SUSPENDED.value
        db.commit()
    return len(pending)


def main() -> int:
    settings = get_settings()
    engine = build_engine(settings)
    try:
        with Session(engine, expire_on_commit=False) as db:
            created = seed_synthetic_knowledge(db, settings)
    finally:
        engine.dispose()
    sys.stdout.write(f"Sentetik bilgi tabanı: {created} kayıt yayımlandı.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
