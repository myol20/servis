import logging
import time
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, forbidden, not_found
from app.models import (
    CaseAttachment,
    CaseStatus,
    CaseSymptom,
    ConsentStatus,
    DiagnosticCase,
    RoleName,
    TriageRecord,
    User,
    Vehicle,
)
from app.models.base import utcnow
from app.models.enums import AnalyticsEventType
from app.repositories.diagnostic import DiagnosticRepository
from app.repositories.resources import ResourceRepository
from app.schemas.diagnostic import (
    MAX_SYMPTOMS,
    AttachmentResponse,
    CaseCreate,
    CaseResponse,
    CaseSummary,
    CaseUpdate,
    CatalogOption,
    DownloadUrlResponse,
    SymptomCatalog,
    SymptomCategory,
    SymptomPayload,
    SymptomResponse,
    TriageContent,
    TriageResponse,
)
from app.services.access import ensure_role, get_owned_or_404
from app.services.analytics import AnalyticsRecorder
from app.services.attachments import (
    UrlSigner,
    extension_for,
    extensions,
    media_types,
    validate_attachment,
)
from app.services.audit import AuditAction, record_audit
from app.services.chronic import ChronicFaults
from app.services.storage import AttachmentStorage, StorageError, scan_upload
from app.triage import (
    SymptomInput,
    SymptomSeverity,
    TriageEngine,
    TriageInput,
    TriageLevel,
    TriageResult,
)
from app.triage.rules import ALWAYS_BLOCKING

logger = logging.getLogger(__name__)


def discard_objects(storage: AttachmentStorage, keys: Iterable[str]) -> None:
    for key in keys:
        try:
            storage.delete(key)
        except StorageError:
            logger.warning("attachment_cleanup_failed")


def _storage_unavailable() -> AppError:
    return AppError("storage_unavailable", "Dosya deposuna şu anda ulaşılamıyor.", 503)


def _conditions(payload: SymptomPayload) -> dict[str, Any]:
    return payload.model_dump(include={"when", "onset"}, exclude_none=True)


class DiagnosticService:
    def __init__(
        self,
        db: Session,
        settings: Settings,
        engine: TriageEngine,
        storage: AttachmentStorage,
        signer: UrlSigner,
    ) -> None:
        self._db = db
        self._settings = settings
        self._engine = engine
        self._storage = storage
        self._signer = signer
        self._repo = DiagnosticRepository(db)
        self._chronic = ChronicFaults(db, allow_synthetic=settings.is_development)
        self._labels = {s.code: s.label for s in engine.rules.symptoms}
        self._lights = {w.code for w in engine.rules.warning_lights}

    # Catalog

    def catalog(self) -> SymptomCatalog:
        rules = self._engine.rules
        categories = []
        for code, label in rules.categories.items():
            symptoms = [
                CatalogOption(code=s.code, label=s.label)
                for s in rules.symptoms
                if s.category == code
            ]
            if symptoms:
                categories.append(
                    SymptomCategory(
                        code=code,
                        label=label,
                        critical=code in rules.critical_categories,
                        symptoms=symptoms,
                    )
                )
        return SymptomCatalog(
            rules_version=rules.version,
            categories=categories,
            warning_lights=[
                CatalogOption(code=w.code, label=w.label) for w in rules.warning_lights
            ],
            attachment_max_bytes=self._settings.attachment_max_bytes,
            attachment_media_types=media_types(),
            attachment_extensions=extensions(),
        )

    # Validation

    def _check_symptoms(self, symptoms: Sequence[SymptomPayload]) -> None:
        if any(s.code not in self._labels for s in symptoms):
            raise AppError("unknown_symptom", "Bilinmeyen bir belirti seçildi.", 422)

    def _check_lights(self, lights: Sequence[str]) -> list[str]:
        if any(code not in self._lights for code in lights):
            raise AppError("unknown_warning_light", "Bilinmeyen bir uyarı lambası seçildi.", 422)
        return list(dict.fromkeys(lights))

    def _check_answers(self, answers: dict[str, str]) -> None:
        questions = self._engine.rules.questions
        for question_id, option_id in answers.items():
            question = questions.get(question_id)
            if question is None or option_id not in {o.id for o in question.options}:
                raise AppError("invalid_triage_answer", "Ek soru yanıtı geçersiz.", 422)

    # Presentation

    @staticmethod
    def _triage_response(record: TriageRecord) -> TriageResponse:
        level = TriageLevel(record.level)
        content = TriageContent.model_validate(record.result_json)
        if level in ALWAYS_BLOCKING:
            content = content.model_copy(update={"safe_checks": [], "diagnosis_allowed": False})
        return TriageResponse(
            **content.model_dump(),
            id=record.id,
            case_id=record.case_id,
            level=level,
            matched_rule_ids=list(record.matched_rule_ids),
            rules_version=record.rules_version,
            created_at=record.created_at,
        )

    def _latest(self, case: DiagnosticCase) -> TriageRecord:
        record = self._repo.latest_triage(case.id)
        if record is None:
            raise not_found()
        return record

    def _present(self, case: DiagnosticCase) -> CaseResponse:
        return CaseResponse(
            id=case.id,
            vehicle_id=case.vehicle_id,
            description=case.description,
            mileage_km=case.mileage_km,
            status=CaseStatus(case.status),
            severity=TriageLevel(case.severity),
            symptoms=[
                SymptomResponse(
                    code=row.symptom_code,
                    label=self._labels.get(row.symptom_code, row.symptom_code),
                    severity=SymptomSeverity(row.severity),
                    when=row.conditions_json.get("when"),
                    onset=row.conditions_json.get("onset"),
                )
                for row in self._repo.symptoms(case.id)
            ],
            warning_lights=list(case.warning_lights),
            triage_answers=dict(case.triage_answers),
            attachments=[
                AttachmentResponse.model_validate(a) for a in self._repo.attachments(case.id)
            ],
            triage=self._triage_response(self._latest(case)),
            chronic_fault=self._chronic.by_case([case.id]).get(case.id),
            created_at=case.created_at,
            updated_at=case.updated_at,
        )

    # Triage

    def _evaluate(self, case: DiagnosticCase, symptoms: Sequence[CaseSymptom]) -> TriageResult:
        return self._engine.evaluate(
            TriageInput(
                symptoms=tuple(
                    SymptomInput(row.symptom_code, SymptomSeverity(row.severity))
                    for row in symptoms
                ),
                warning_lights=tuple(case.warning_lights),
                description=case.description,
                answers=dict(case.triage_answers),
            )
        )

    def _record_triage(
        self, user: User, case: DiagnosticCase, result: TriageResult
    ) -> TriageRecord:
        content = asdict(result)
        for key in ("level", "matched_rule_ids", "rules_version"):
            content.pop(key)
        created = utcnow()
        previous = self._repo.latest_triage(case.id)
        if previous is not None and created <= previous.created_at:
            created = previous.created_at + timedelta(microseconds=1)
        record = TriageRecord(
            id=uuid.uuid4(),
            case_id=case.id,
            level=result.level.value,
            matched_rule_ids=list(result.matched_rule_ids),
            rules_version=result.rules_version,
            result_json=TriageContent.model_validate(content).model_dump(mode="json"),
            created_at=created,
        )
        case.severity = record.level
        self._repo.add(record)
        summary = {
            "triage_level": record.level,
            "matched_rule_ids": record.matched_rule_ids,
            "rules_version": record.rules_version,
        }
        record_audit(
            self._db,
            AuditAction.CASE_TRIAGED,
            actor_user_id=user.id,
            entity_type="diagnostic_case",
            entity_id=case.id,
            metadata=summary,
        )
        logger.info("triage_completed", extra={"case_id": str(case.id), **summary})
        return record

    def _retriage(self, user: User, case: DiagnosticCase) -> TriageRecord:
        self._db.flush()
        return self._record_triage(user, case, self._evaluate(case, self._repo.symptoms(case.id)))

    def triage_result(self, user: User, case: DiagnosticCase) -> TriageResponse:
        get_owned_or_404(case, user)
        return self._triage_response(self._latest(case))

    def run_triage(
        self, user: User, case: DiagnosticCase, answers: dict[str, str]
    ) -> TriageResponse:
        case = self._locked(user, case)
        self._check_answers(answers)
        if answers:
            case.triage_answers = {**case.triage_answers, **answers}
        record = self._retriage(user, case)
        self._db.commit()
        return self._triage_response(record)

    # CRUD

    def _locked(self, user: User, case: DiagnosticCase) -> DiagnosticCase:
        get_owned_or_404(case, user)
        return get_owned_or_404(self._repo.lock(case.id), user)

    def list_cases(
        self, user: User, vehicle_id: uuid.UUID | None, limit: int, offset: int
    ) -> tuple[list[CaseSummary], int]:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        if vehicle_id is not None:
            get_owned_or_404(ResourceRepository(self._db).get(Vehicle, vehicle_id), user)
        rows, total = self._repo.for_owner(user.id, vehicle_id, limit, offset)
        chronic = self._chronic.by_case([row.id for row in rows])
        return [
            CaseSummary.model_validate(row).model_copy(
                update={"chronic_fault": chronic.get(row.id)}
            )
            for row in rows
        ], total

    def read(self, user: User, case: DiagnosticCase) -> CaseResponse:
        return self._present(get_owned_or_404(case, user))

    @staticmethod
    def _symptom_row(case_id: uuid.UUID, payload: SymptomPayload) -> CaseSymptom:
        return CaseSymptom(
            id=uuid.uuid4(),
            case_id=case_id,
            symptom_code=payload.code,
            severity=payload.severity.value,
            conditions_json=_conditions(payload),
        )

    def create(self, user: User, data: CaseCreate) -> CaseResponse:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        vehicle = get_owned_or_404(ResourceRepository(self._db).get(Vehicle, data.vehicle_id), user)
        self._check_symptoms(data.symptoms)
        case = DiagnosticCase(
            id=uuid.uuid4(),
            vehicle_id=vehicle.id,
            owner_user_id=user.id,
            description=data.description,
            mileage_km=data.mileage_km if data.mileage_km is not None else vehicle.mileage_km,
            warning_lights=self._check_lights(data.warning_lights),
            triage_answers={},
            status=CaseStatus.OPEN.value,
        )
        rows = [self._symptom_row(case.id, payload) for payload in data.symptoms]
        # Triage runs before anything is persisted.
        result = self._evaluate(case, rows)
        case.severity = result.level.value
        self._repo.add(case)
        self._db.flush()
        for row in rows:
            self._repo.add(row)
        record_audit(
            self._db,
            AuditAction.CASE_CREATED,
            actor_user_id=user.id,
            entity_type="diagnostic_case",
            entity_id=case.id,
            metadata={"vehicle_id": str(vehicle.id)},
        )
        self._record_triage(user, case, result)
        AnalyticsRecorder(self._db).record(user.id, case.id, AnalyticsEventType.CASE_CREATED)
        self._db.commit()
        return self._present(case)

    def _replace_symptoms(self, case: DiagnosticCase, symptoms: Sequence[SymptomPayload]) -> None:
        existing = {row.symptom_code: row for row in self._repo.symptoms(case.id)}
        wanted = {payload.code for payload in symptoms}
        for code, row in existing.items():
            if code not in wanted:
                self._repo.delete(row)
        self._upsert_symptoms(case, symptoms, existing)

    def _upsert_symptoms(
        self,
        case: DiagnosticCase,
        symptoms: Sequence[SymptomPayload],
        existing: dict[str, CaseSymptom],
    ) -> None:
        for payload in symptoms:
            row = existing.get(payload.code)
            if row is None:
                self._repo.add(self._symptom_row(case.id, payload))
            else:
                row.severity = payload.severity.value
                row.conditions_json = _conditions(payload)

    def _audit_update(self, user: User, case: DiagnosticCase, fields: Iterable[str]) -> None:
        record_audit(
            self._db,
            AuditAction.CASE_UPDATED,
            actor_user_id=user.id,
            entity_type="diagnostic_case",
            entity_id=case.id,
            metadata={"fields": sorted(fields)},
        )

    def update(self, user: User, case: DiagnosticCase, data: CaseUpdate) -> CaseResponse:
        case = self._locked(user, case)
        fields = data.model_fields_set
        if "description" in fields:
            case.description = data.description
        if "mileage_km" in fields:
            case.mileage_km = data.mileage_km
        if data.status is not None:
            case.status = data.status.value
        if data.symptoms is not None:
            self._check_symptoms(data.symptoms)
            self._replace_symptoms(case, data.symptoms)
        if data.warning_lights is not None:
            case.warning_lights = self._check_lights(data.warning_lights)
        if fields:
            self._audit_update(user, case, fields)
        if fields & {"description", "symptoms", "warning_lights"}:
            # Earlier follow-up answers describe the previous input.
            case.triage_answers = {}
            case.updated_at = utcnow()
            self._retriage(user, case)
        self._db.commit()
        return self._present(case)

    def add_symptoms(
        self, user: User, case: DiagnosticCase, symptoms: Sequence[SymptomPayload]
    ) -> CaseResponse:
        case = self._locked(user, case)
        self._check_symptoms(symptoms)
        existing = {row.symptom_code: row for row in self._repo.symptoms(case.id)}
        if len(existing.keys() | {s.code for s in symptoms}) > MAX_SYMPTOMS:
            raise AppError("too_many_symptoms", "Çok fazla belirti seçildi.", 422)
        self._upsert_symptoms(case, symptoms, existing)
        case.updated_at = utcnow()
        self._audit_update(user, case, ["symptoms"])
        self._retriage(user, case)
        self._db.commit()
        return self._present(case)

    def delete(self, user: User, case: DiagnosticCase) -> None:
        case = self._locked(user, case)
        keys = [a.storage_key for a in self._repo.attachments(case.id)]
        record_audit(
            self._db,
            AuditAction.CASE_DELETED,
            actor_user_id=user.id,
            entity_type="diagnostic_case",
            entity_id=case.id,
        )
        AnalyticsRecorder(self._db).forget_cases(user.id, [case.id])
        self._repo.delete(case)
        self._db.commit()
        discard_objects(self._storage, keys)

    # Attachments

    def _attachment(self, case: DiagnosticCase, attachment_id: uuid.UUID) -> CaseAttachment:
        attachment = self._repo.attachment(case.id, attachment_id)
        if attachment is None:
            raise not_found()
        return attachment

    @staticmethod
    def _require_consent(attachment: CaseAttachment) -> None:
        if attachment.consent_status != ConsentStatus.GRANTED.value:
            raise forbidden("Bu dosyaya erişmek için onay verilmelidir.", "consent_required")

    def _audit_attachment(
        self, user: User, action: AuditAction, attachment: CaseAttachment, **extra: str
    ) -> None:
        record_audit(
            self._db,
            action,
            actor_user_id=user.id,
            entity_type="case_attachment",
            entity_id=attachment.id,
            metadata={"case_id": str(attachment.case_id), **extra},
        )

    def attachments(self, user: User, case: DiagnosticCase) -> list[CaseAttachment]:
        get_owned_or_404(case, user)
        return self._repo.attachments(case.id)

    def upload(
        self,
        user: User,
        case: DiagnosticCase,
        content: bytes,
        content_type: str,
        extension: str,
        consent: bool,
    ) -> CaseAttachment:
        case = self._locked(user, case)
        scan_upload(self._storage, content, self._settings.attachment_max_bytes)
        media_type = validate_attachment(
            content, content_type, extension, self._settings.attachment_max_bytes
        )
        if self._repo.attachment_count(case.id) >= self._settings.attachment_max_per_case:
            raise AppError("attachment_limit_reached", "Bu vaka için dosya sınırına ulaşıldı.", 409)
        try:
            key = self._storage.put(content)
        except StorageError:
            raise _storage_unavailable() from None
        status = ConsentStatus.GRANTED if consent else ConsentStatus.PENDING
        attachment = CaseAttachment(
            id=uuid.uuid4(),
            case_id=case.id,
            storage_key=key,
            media_type=media_type,
            size_bytes=len(content),
            consent_status=status.value,
            consent_updated_at=utcnow() if consent else None,
        )
        try:
            self._repo.add(attachment)
            self._audit_attachment(
                user,
                AuditAction.ATTACHMENT_UPLOADED,
                attachment,
                media_type=media_type,
                consent_status=status.value,
            )
            self._db.commit()
        except Exception:
            self._db.rollback()
            discard_objects(self._storage, [key])
            raise
        return attachment

    def set_consent(
        self, user: User, case: DiagnosticCase, attachment_id: uuid.UUID, status: ConsentStatus
    ) -> CaseAttachment:
        case = self._locked(user, case)
        attachment = self._attachment(case, attachment_id)
        attachment.consent_status = status.value
        attachment.consent_updated_at = utcnow()
        self._audit_attachment(
            user, AuditAction.ATTACHMENT_CONSENT_CHANGED, attachment, consent_status=status.value
        )
        self._db.commit()
        return attachment

    def download_url(
        self, user: User, case: DiagnosticCase, attachment_id: uuid.UUID
    ) -> DownloadUrlResponse:
        get_owned_or_404(case, user)
        attachment = self._attachment(case, attachment_id)
        self._require_consent(attachment)
        expires = int(time.time()) + self._settings.attachment_url_ttl_seconds
        signature = self._signer.sign(attachment.id, user.id, expires)
        path = f"/diagnostic-cases/{case.id}/attachments/{attachment.id}/content"
        return DownloadUrlResponse(
            url=f"{path}?expires={expires}&signature={signature}",
            expires_at=datetime.fromtimestamp(expires, UTC),
        )

    def download(
        self,
        user: User,
        case: DiagnosticCase,
        attachment_id: uuid.UUID,
        expires: int,
        signature: str,
    ) -> tuple[bytes, str, str]:
        get_owned_or_404(case, user)
        attachment = self._attachment(case, attachment_id)
        self._require_consent(attachment)
        if not self._signer.verify(attachment.id, user.id, expires, signature):
            raise forbidden("İndirme bağlantısı geçersiz.", "invalid_signature")
        if expires <= int(time.time()):
            raise forbidden("İndirme bağlantısının süresi doldu.", "signature_expired")
        try:
            content = self._storage.get(attachment.storage_key)
        except StorageError:
            raise _storage_unavailable() from None
        self._audit_attachment(user, AuditAction.ATTACHMENT_ACCESSED, attachment)
        self._db.commit()
        filename = f"ek-{attachment.id.hex[:8]}.{extension_for(attachment.media_type)}"
        return content, attachment.media_type, filename

    def delete_attachment(self, user: User, case: DiagnosticCase, attachment_id: uuid.UUID) -> None:
        case = self._locked(user, case)
        attachment = self._attachment(case, attachment_id)
        key = attachment.storage_key
        self._audit_attachment(user, AuditAction.ATTACHMENT_DELETED, attachment)
        self._repo.delete(attachment)
        self._db.commit()
        discard_objects(self._storage, [key])
