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
