import uuid
from collections.abc import Mapping
from enum import StrEnum
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import request_id_var
from app.core.redaction import redact
from app.models import AuditLog
from app.repositories.resources import AuditRepository


class AuditAction(StrEnum):
    USER_REGISTERED = "auth.register"
    LOGIN = "auth.login"
    LOGOUT = "auth.logout"
    RESET_REQUESTED = "auth.password_reset_requested"
    RESET_COMPLETED = "auth.password_reset"
    ROLE_GRANTED = "role.granted"
    ROLE_REVOKED = "role.revoked"
    ADMIN_USER_STATUS_CHANGED = "admin.user_status_changed"
    CATALOG_IMPORTED = "catalog.imported"
    VEHICLE_CREATED = "vehicle.created"
    VEHICLE_UPDATED = "vehicle.updated"
    VEHICLE_DELETED = "vehicle.deleted"
    MAINTENANCE_ADDED = "vehicle.maintenance_added"
    MAINTENANCE_DELETED = "vehicle.maintenance_deleted"
    VARIANT_REQUEST_REVIEWED = "variant_request.reviewed"
    CASE_CREATED = "case.created"
    CASE_UPDATED = "case.updated"
    CASE_DELETED = "case.deleted"
    CASE_TRIAGED = "case.triaged"
    CASE_EVALUATED = "case.evaluated"
    ATTACHMENT_UPLOADED = "case.attachment_uploaded"
    ATTACHMENT_CONSENT_CHANGED = "case.attachment_consent_changed"
    ATTACHMENT_ACCESSED = "case.attachment_accessed"
    ATTACHMENT_DELETED = "case.attachment_deleted"
    KNOWLEDGE_CREATED = "knowledge.created"
    KNOWLEDGE_UPDATED = "knowledge.updated"
    KNOWLEDGE_DELETED = "knowledge.deleted"
    KNOWLEDGE_SUBMITTED = "knowledge.submitted"
    KNOWLEDGE_REVIEWED = "knowledge.reviewed"
    KNOWLEDGE_PUBLISHED = "knowledge.published"
    KNOWLEDGE_DEPRECATED = "knowledge.deprecated"
    KNOWLEDGE_DRAFT_OPENED = "knowledge.draft_opened"
    LOCATION_CONSENT_GRANTED = "consent.location_granted"
    LOCATION_CONSENT_WITHDRAWN = "consent.location_withdrawn"
    SERVICE_APPLICATION_SUBMITTED = "service.application_submitted"
    SERVICE_APPLICATION_REVIEWED = "service.application_reviewed"
    SERVICE_BRANCH_UPDATED = "service.branch_updated"
    SERVICE_SPONSORSHIP_CHANGED = "service.sponsorship_changed"
    SERVICE_DOCUMENT_UPLOADED = "service.document_uploaded"
    SERVICE_DOCUMENT_ACCESSED = "service.document_accessed"
    PHONE_VERIFICATION_SENT = "service.phone_verification_sent"
    PHONE_VERIFIED = "service.phone_verified"
    APPOINTMENT_REQUESTED = "appointment.requested"
    APPOINTMENT_CANCELLED = "appointment.cancelled"
    APPOINTMENT_DECIDED = "appointment.decided"
    MECHANIC_PROFILE_SAVED = "mechanic.profile_saved"
    MECHANIC_REVIEWED = "mechanic.reviewed"
    MECHANIC_DOCUMENT_UPLOADED = "mechanic.document_uploaded"
    MECHANIC_DOCUMENT_ACCESSED = "mechanic.document_accessed"
    MECHANIC_BRANCH_LINKED = "mechanic.branch_linked"
    MECHANIC_BRANCH_UNLINKED = "mechanic.branch_unlinked"
    ASSIGNMENT_CREATED = "case.assignment_created"
    ASSIGNMENT_CHANGED = "case.assignment_changed"
    CASE_SHARE_CHANGED = "case.share_changed"
    CASE_MESSAGE_SENT = "case.message_sent"
    REPAIR_OUTCOME_RECORDED = "case.repair_outcome_recorded"
    REPAIR_OUTCOME_DECIDED = "case.repair_outcome_decided"
    ML_CONSENT_GRANTED = "consent.ml_training_granted"
    ML_CONSENT_WITHDRAWN = "consent.ml_training_withdrawn"
    SUGGESTION_FEEDBACK_SAVED = "case.suggestion_feedback_saved"
    LABEL_CREATED = "ml.label_created"
    LABEL_REVIEWED = "ml.label_reviewed"
    LABEL_DISPUTED = "ml.label_disputed"
    ML_DATASET_EXPORTED = "ml.dataset_exported"
    ML_EXPORT_BLOCKED = "ml.export_blocked"
    MFA_ENABLED = "auth.mfa_enabled"
    MFA_VERIFIED = "auth.mfa_verified"
    MFA_DISABLED = "auth.mfa_disabled"
    MFA_RECOVERY_USED = "auth.mfa_recovery_used"
    DATA_EXPORTED = "privacy.data_exported"
    ACCOUNT_DELETED = "privacy.account_deleted"
    ANALYTICS_CONSENT_GRANTED = "consent.analytics_granted"
    ANALYTICS_CONSENT_WITHDRAWN = "consent.analytics_withdrawn"
    PILOT_REVIEW_RECORDED = "pilot.review_recorded"


def record_audit(
    db: Session,
    action: AuditAction,
    *,
    actor_user_id: uuid.UUID | None,
    entity_type: str,
    entity_id: uuid.UUID | None,
    metadata: Mapping[str, Any] | None = None,
) -> AuditLog:
    """Add an audit entry to the caller's transaction; the caller commits."""
    details: dict[str, Any] = redact(dict(metadata or {}))
    request_id = request_id_var.get()
    if request_id:
        details["request_id"] = request_id
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action.value,
        entity_type=entity_type,
        entity_id=entity_id,
        metadata_json=details,
    )
    AuditRepository(db).add(entry)
    return entry
