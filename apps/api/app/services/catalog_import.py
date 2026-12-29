import csv
import io
import json
import uuid
from typing import Any, Literal

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import RoleName, User
from app.models.vehicle import catalog_key, variant_identity
from app.schemas.vehicle import CatalogEntry, CatalogImportReport, ImportRowError
from app.services.access import ensure_role
from app.services.audit import AuditAction, record_audit
from app.services.catalog import CatalogWriter, invalid

MAX_IMPORT_ROWS = 5000
REQUIRED_COLUMNS = (
    "make",
    "model",
    "model_year",
    "body_type",
    "fuel_type",
    "transmission",
    "market",
)
COLUMNS = frozenset(CatalogEntry.model_fields)

_ERROR_MESSAGES = {
    "missing": "Zorunlu alan eksik.",
    "extra_forbidden": "Bilinmeyen alan.",
    "literal_error": "İzin verilmeyen değer.",
    "int_parsing": "Tam sayı olmalı.",
    "int_type": "Tam sayı olmalı.",
    "int_from_float": "Tam sayı olmalı.",
    "string_type": "Metin olmalı.",
    "string_too_short": "Alan boş olamaz.",
    "string_too_long": "Alan çok uzun.",
    "greater_than": "Değer izin verilen aralığın dışında.",
    "greater_than_equal": "Değer izin verilen aralığın dışında.",
    "less_than_equal": "Değer izin verilen aralığın dışında.",
}

Row = tuple[int, Any]


def _parse_csv(content: str) -> list[Row]:
    first_line = content.lstrip().split("\n", 1)[0]
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
    reader = csv.DictReader(io.StringIO(content.lstrip("﻿")), delimiter=delimiter)
    try:
        header = [name.strip() for name in reader.fieldnames or []]
        if len(set(header)) != len(header):
            raise invalid("invalid_import_file", "CSV başlığında yinelenen sütun var.")
        missing = [name for name in REQUIRED_COLUMNS if name not in header]
        if missing:
            raise invalid(
                "invalid_import_file", f"CSV başlığında eksik sütunlar: {', '.join(missing)}."
            )
        unknown = [name for name in header if name not in COLUMNS]
        if unknown:
            raise invalid("invalid_import_file", "CSV başlığında bilinmeyen sütun var.")
        reader.fieldnames = header
        rows: list[Row] = []
        for record in reader:
            if len(rows) >= MAX_IMPORT_ROWS:
                raise invalid("too_many_rows", f"En fazla {MAX_IMPORT_ROWS} satır yüklenebilir.")
            rows.append((reader.line_num, record))
        return rows
    except csv.Error:
        raise invalid("invalid_import_file", "CSV dosyası okunamadı.") from None


def _parse_json(content: str) -> list[Row]:
    try:
        data = json.loads(content)
    except (json.JSONDecodeError, RecursionError):
        raise invalid("invalid_import_file", "JSON dosyası okunamadı.") from None
    if isinstance(data, dict):
        data = data.get("variants")
    if not isinstance(data, list):
        raise invalid(
            "invalid_import_file", "JSON bir liste veya 'variants' listesi içeren nesne olmalı."
        )
    if len(data) > MAX_IMPORT_ROWS:
        raise invalid("too_many_rows", f"En fazla {MAX_IMPORT_ROWS} satır yüklenebilir.")
    return list(enumerate(data, start=1))


def _validation_errors(row: int, exc: ValidationError) -> list[ImportRowError]:
    errors = []
    for item in exc.errors(include_input=False, include_url=False):
        kind = item["type"]
        field = str(item["loc"][0]) if item["loc"] else None
        if kind == "value_error" and field is None:
            field, message = "engine_code", "Motor kodu veya motor hacmi gerekli."
        else:
            message = _ERROR_MESSAGES.get(kind, "Geçersiz değer.")
        errors.append(ImportRowError(row=row, field=field, code="invalid_value", message=message))
    return errors


def _validate_row(row: int, raw: Any) -> CatalogEntry | list[ImportRowError]:
    if not isinstance(raw, dict):
        return [
            ImportRowError(
                row=row, field=None, code="invalid_row", message="Satır bir nesne olmalı."
            )
        ]
    if None in raw:
        return [
            ImportRowError(
                row=row,
                field=None,
                code="invalid_row",
                message="Satırda başlıktan fazla sütun var.",
            )
        ]
    booleans = [str(name) for name, value in raw.items() if isinstance(value, bool)]
    if booleans:
        return [
            ImportRowError(row=row, field=name, code="invalid_value", message="Geçersiz değer.")
            for name in booleans
        ]
    try:
        return CatalogEntry.model_validate(raw)
    except ValidationError as exc:
        return _validation_errors(row, exc)


class CatalogImportService:
    def __init__(self, db: Session) -> None:
        self._db = db

    def run(
        self,
        actor: User | None,
        file_format: Literal["csv", "json"],
        content: str,
        dry_run: bool,
    ) -> CatalogImportReport:
        if actor is not None:
            ensure_role(actor, RoleName.PLATFORM_ADMIN)
        rows = _parse_csv(content) if file_format == "csv" else _parse_json(content)
        if not rows:
            raise invalid("invalid_import_file", "Dosyada içe aktarılacak satır yok.")

        writer = CatalogWriter(self._db)
        seen: dict[tuple[str, str, str], int] = {}
        errors: list[ImportRowError] = []
        valid = 0

        for number, raw in rows:
            result = _validate_row(number, raw)
            if isinstance(result, list):
                errors.extend(result)
                continue
            key = (
                catalog_key(result.make),
                catalog_key(result.model),
                variant_identity(result.model_dump()),
            )
            if key in seen:
                errors.append(
                    ImportRowError(
                        row=number,
                        field=None,
                        code="duplicate_in_file",
                        message=f"Bu varyant dosyada {seen[key]}. satırda zaten var.",
                    )
                )
                continue
            seen[key] = number
            if writer.exists(result):
                errors.append(
                    ImportRowError(
                        row=number,
                        field=None,
                        code="duplicate_in_catalog",
                        message="Bu varyant katalogda zaten kayıtlı.",
                    )
                )
                continue
            valid += 1
            if not dry_run:
                writer.add(result)

        failed = len(rows) - valid
        if not dry_run:
            self._commit(actor.id if actor else None, valid, failed)
        return CatalogImportReport(
            dry_run=dry_run,
            total_rows=len(rows),
            valid_rows=valid,
            created_rows=0 if dry_run else valid,
            failed_rows=failed,
            errors=errors,
        )

    def _commit(self, actor_id: uuid.UUID | None, created: int, failed: int) -> None:
        record_audit(
            self._db,
            AuditAction.CATALOG_IMPORTED,
            actor_user_id=actor_id,
            entity_type="vehicle_catalog",
            entity_id=None,
            metadata={"created_rows": created, "failed_rows": failed},
        )
        try:
            self._db.commit()
        except IntegrityError:
            self._db.rollback()
            raise AppError(
                "catalog_conflict",
                "Katalog bu sırada değişti. Lütfen içe aktarmayı yeniden deneyin.",
                409,
            ) from None
