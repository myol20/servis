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


class ConsentPurpose(StrEnum):
    LOCATION_SEARCH = "location_search"
    APPOINTMENT_SHARE = "appointment_share"
    CASE_SHARE_SYMPTOMS = "case_share.symptoms"
    CASE_SHARE_ATTACHMENTS = "case_share.attachments"
    CASE_SHARE_VEHICLE = "case_share.vehicle"
    CASE_SHARE_CONTACT = "case_share.contact"
    ML_TRAINING_DATA = "ml_training_data"
    ANALYTICS = "analytics"


class AnalyticsEventType(StrEnum):
    CASE_CREATED = "case_created"
    APPOINTMENT_REQUESTED = "appointment_requested"
    APPOINTMENT_CONFIRMED = "appointment_confirmed"
    APPOINTMENT_REJECTED = "appointment_rejected"
    REPAIR_OUTCOME = "repair_outcome"
    TOP3_RESULT = "top3_result"
    SATISFACTION = "satisfaction"
    ROUTING_REVIEW = "routing_review"
    TRIAGE_REVIEW = "triage_review"


class FeedbackAuthor(StrEnum):
    OWNER = "owner"
    MECHANIC = "mechanic"


class FeedbackVerdict(StrEnum):
    ACCURATE = "accurate"
    INACCURATE = "inaccurate"
    UNSURE = "unsure"


class LabelStatus(StrEnum):
    PROPOSED = "proposed"
    VERIFIED = "verified"
    DISPUTED = "disputed"
    REJECTED = "rejected"


class LabelerKind(StrEnum):
    MECHANIC = "mechanic"
    EXPERT = "expert"


class VerificationMethod(StrEnum):
    DIAGNOSTIC_TEST = "diagnostic_test"
    VISUAL_INSPECTION = "visual_inspection"
    PART_REPLACEMENT = "part_replacement"
    ROAD_TEST = "road_test"
