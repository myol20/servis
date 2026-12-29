"""Loads the synthetic catalog into a development database."""

import sys
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import build_engine
from app.schemas.vehicle import CatalogImportReport
from app.services.catalog_import import CatalogImportService

SYNTHETIC_CATALOG = Path(__file__).with_name("synthetic_catalog.json")


def synthetic_catalog() -> str:
    return SYNTHETIC_CATALOG.read_text(encoding="utf-8")


def seed_synthetic_catalog(db: Session, settings: Settings) -> CatalogImportReport:
    if settings.environment not in {"development", "test"}:
        raise RuntimeError("Synthetic catalog can only be loaded in development or test")
    return CatalogImportService(db).run(None, "json", synthetic_catalog(), dry_run=False)


def main() -> int:
    settings = get_settings()
    engine = build_engine(settings)
    try:
        with Session(engine) as db:
            report = seed_synthetic_catalog(db, settings)
    finally:
        engine.dispose()
    sys.stdout.write(f"Sentetik katalog: {report.created_rows} varyant eklendi.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
