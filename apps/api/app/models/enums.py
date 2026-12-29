from enum import StrEnum


class RoleName(StrEnum):
    VEHICLE_OWNER = "vehicle_owner"
    MECHANIC = "mechanic"
    SERVICE_MANAGER = "service_manager"
    TECHNICAL_EDITOR = "technical_editor"
    PLATFORM_ADMIN = "platform_admin"


class UserStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


class VerificationStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    SUSPENDED = "suspended"


class VariantStatus(StrEnum):
    VERIFIED = "verified"
    PENDING = "pending"
    REJECTED = "rejected"


class VariantRequestStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class VariantRequestReason(StrEnum):
    UNKNOWN = "unknown"
    NOT_LISTED = "not_listed"
    UNSURE = "unsure"


class MaintenanceType(StrEnum):
    PERIODIC = "periodic"
    OIL_CHANGE = "oil_change"
    BRAKES = "brakes"
    TIRES = "tires"
    BATTERY = "battery"
    INSPECTION = "inspection"
    REPAIR = "repair"
    OTHER = "other"


class CaseStatus(StrEnum):
    OPEN = "open"
    CLOSED = "closed"


class ReviewStatus(StrEnum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    PUBLISHED = "published"
    DEPRECATED = "deprecated"


class FaultSeverity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class EvidenceLevel(StrEnum):
    """Provisional scale until OD-11 is decided."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ConfidenceBand(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class SourceType(StrEnum):
    MANUFACTURER_BULLETIN = "manufacturer_bulletin"
    LICENSED_PROVIDER = "licensed_provider"
    SERVICE_RECORD = "service_record"
    PUBLIC_FOREIGN = "public_foreign"
    FORUM_OR_SOCIAL = "forum_or_social"
    SYNTHETIC = "synthetic"


class ReviewDecision(StrEnum):
    APPROVED = "approved"
    CHANGES_REQUESTED = "changes_requested"


class ReleaseAction(StrEnum):
    PUBLISH = "publish"
    DEPRECATE = "deprecate"


class ConsentStatus(StrEnum):
    PENDING = "pending"
    GRANTED = "granted"
    REVOKED = "revoked"


class ServiceSpecialtyCode(StrEnum):
    GENERAL = "general"
    ENGINE = "engine"
    TRANSMISSION = "transmission"
    BRAKES = "brakes"
    SUSPENSION = "suspension"
    ELECTRICAL = "electrical"
    CLIMATE = "climate"
    TIRES = "tires"
    BODY = "body"


class ApplicationStatus(StrEnum):
    SUBMITTED = "submitted"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class DocumentType(StrEnum):
    TAX_CERTIFICATE = "tax_certificate"
    BUSINESS_LICENSE = "business_license"
    OTHER = "other"


class AppointmentStatus(StrEnum):
    REQUESTED = "requested"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class MechanicDocumentType(StrEnum):
    IDENTITY = "identity"
    QUALIFICATION = "qualification"
    OTHER = "other"


class AssignmentStatus(StrEnum):
    OFFERED = "offered"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ShareScope(StrEnum):
    SYMPTOMS = "symptoms"
    ATTACHMENTS = "attachments"
    VEHICLE = "vehicle"
    CONTACT = "contact"


class MessageKind(StrEnum):
    MESSAGE = "message"
    QUESTION = "question"
    OFFER = "offer"
