import logging
import secrets
import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.encryption import MASK_PREFIX, DecryptionError, FieldCipher, mask_identifier
from app.core.errors import AppError, unauthorized
from app.core.rate_limit import Limit, RateLimiter
from app.core.security import PasswordHasher
from app.models import Base, CaseMessage, User, UserStatus, Vehicle
from app.models.base import utcnow
from app.repositories.privacy import PrivacyRepository
from app.services.audit import AuditAction, record_audit
from app.services.diagnostic import discard_objects
from app.services.storage import AttachmentStorage

logger = logging.getLogger(__name__)

EXPORT_VERSION = "1"
DELETED_NAME = "Silinmiş kullanıcı"
DELETED_MESSAGE = "[Silinmiş hesabın mesajı]"
_HIDDEN_COLUMNS = frozenset(
    {
        "password_hash",
        "token_hash",
        "code_hash",
        "storage_key",
        "vin_encrypted",
        "plate_encrypted",
        "secret_encrypted",
        "recovery_code_hashes",
        "metadata_json",
        "mechanic_id",
    }
)


def _plain(value: Any) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    return value


def _row(record: Base, user_id: uuid.UUID) -> dict[str, Any]:
    """Serialize a record without secrets or identifiers of other people."""
    data: dict[str, Any] = {}
    for column in inspect(type(record)).columns:
        name = column.key
        if name in _HIDDEN_COLUMNS or name.endswith("user_id"):
            continue
        data[name] = _plain(getattr(record, name))
    if isinstance(record, CaseMessage):
        data["sent_by_me"] = record.sender_user_id == user_id
    return data


class PrivacyService:
    def __init__(
        self,
        db: Session,
        settings: Settings,
        cipher: FieldCipher,
        hasher: PasswordHasher,
        limiter: RateLimiter,
        attachments: AttachmentStorage,
        documents: AttachmentStorage,
    ) -> None:
        self._db = db
        self._settings = settings
        self._cipher = cipher
        self._hasher = hasher
        self._limiter = limiter
        self._attachments = attachments
        self._documents = documents
        self._repo = PrivacyRepository(db)

    def _masked(self, vehicle: Vehicle, field: str, ciphertext: bytes | None) -> str | None:
        if ciphertext is None:
            return None
        try:
            return mask_identifier(
                self._cipher.decrypt(ciphertext, f"vehicle:{vehicle.id}:{field}")
            )
        except DecryptionError:
            return MASK_PREFIX

    def export(self, user: User) -> dict[str, Any]:
        self._limiter.consume(
            Limit("privacy:export", str(user.id), self._settings.privacy_exports_max_per_user)
        )
        vehicles = []
        for vehicle in self._repo.vehicles(user.id):
            item = _row(vehicle, user.id)
            item["vin_masked"] = self._masked(vehicle, "vin", vehicle.vin_encrypted)
            item["plate_masked"] = self._masked(vehicle, "plate", vehicle.plate_encrypted)
            vehicles.append(item)
        sections = {
            name: [_row(record, user.id) for record in records]
            for name, records in self._repo.sections(user.id).items()
        }
        payload: dict[str, Any] = {
            "export_version": EXPORT_VERSION,
            "generated_at": utcnow().isoformat(),
            "account": {
                "id": str(user.id),
                "name": user.name,
                "email": user.email,
                "phone": user.phone,
                "status": user.status,
                "roles": sorted(user.roles),
                "created_at": user.created_at.isoformat(),
                "mfa_enabled": user.mfa_enabled,
            },
            "vehicles": vehicles,
            **sections,
        }
        record_audit(
            self._db,
            AuditAction.DATA_EXPORTED,
            actor_user_id=user.id,
            entity_type="user",
            entity_id=user.id,
        )
        self._db.commit()
        logger.info("data_exported", extra={"user_id": str(user.id)})
        return payload

    def delete_account(self, user: User, password: str) -> None:
        self._limiter.consume(
            Limit("privacy:delete", str(user.id), self._settings.account_deletion_max_per_user)
        )
        locked = self._repo.lock_user(user.id)
        if locked is None or locked.status != UserStatus.ACTIVE.value:
            raise unauthorized()
        if not self._hasher.verify(locked.password_hash, password):
            raise AppError("invalid_credentials", "Parola hatalı.", 400)

        user_id = locked.id
        now = utcnow()
        attachment_keys = self._repo.attachment_keys(user_id)
        document_keys = self._repo.erase(user_id, now, DELETED_MESSAGE)

        locked.name = DELETED_NAME
        locked.email = f"deleted-{user_id.hex}@deleted.invalid"
        locked.phone = None
        locked.password_hash = self._hasher.hash(secrets.token_urlsafe(32))
        locked.status = UserStatus.SUSPENDED.value
        locked.deleted_at = now
        locked.user_roles.clear()
        record_audit(
            self._db,
            AuditAction.ACCOUNT_DELETED,
            actor_user_id=user_id,
            entity_type="user",
            entity_id=user_id,
        )
        self._db.commit()
        discard_objects(self._attachments, attachment_keys)
        discard_objects(self._documents, document_keys)
        logger.info("account_deleted", extra={"user_id": str(user_id)})
