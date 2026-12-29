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


class ConsentStatus(StrEnum):
    PENDING = "pending"
    GRANTED = "granted"
    REVOKED = "revoked"
