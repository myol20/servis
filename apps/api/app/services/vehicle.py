import logging
import uuid
from typing import Any

from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.core.encryption import MASK_PREFIX, DecryptionError, FieldCipher, mask_identifier
from app.core.errors import AppError, not_found
from app.core.redaction import redact_text
from app.models import (
    MaintenanceRecord,
    RoleName,
    User,
    VariantRequestReason,
    VariantRequestStatus,
    VariantStatus,
    VariantVerificationRequest,
    Vehicle,
    VehicleMileageEntry,
)
from app.models.base import utcnow
from app.models.vehicle import catalog_key
from app.repositories.diagnostic import DiagnosticRepository
from app.repositories.vehicle import CatalogRepository, VariantRequestRepository, VehicleRepository
from app.schemas.vehicle import (
    MaintenanceCreate,
    MaintenanceResponse,
    VariantSelection,
    VehicleCreate,
    VehicleResponse,
    VehicleUpdate,
    VehicleVariantSummary,
    VehicleVerification,
    VinDecodeResponse,
    VinSuggestion,
)
from app.services.access import ensure_role, get_owned_or_404
from app.services.analytics import AnalyticsRecorder
from app.services.audit import AuditAction, record_audit
from app.services.catalog import CatalogService, variant_summary
from app.services.chronic import ChronicFaults
from app.services.diagnostic import discard_objects
from app.services.storage import AttachmentStorage
from app.services.vin_decoder import VinDecoder, VinDecoderError

logger = logging.getLogger(__name__)

_MAX_CANDIDATES = 10


def _context(vehicle_id: uuid.UUID, field: str) -> str:
    return f"vehicle:{vehicle_id}:{field}"


def _scrub(text: str | None) -> str | None:
    return redact_text(text) if text is not None else None


class VehicleService:
    def __init__(
        self,
        db: Session,
        cipher: FieldCipher,
        decoder: VinDecoder,
        storage: AttachmentStorage | None = None,
        *,
        allow_synthetic: bool = False,
    ) -> None:
        self._db = db
        self._storage = storage
        self._cipher = cipher
        self._decoder = decoder
        self._repo = VehicleRepository(db)
        self._requests = VariantRequestRepository(db)
        self._catalog = CatalogService(db)
        self._chronic = ChronicFaults(db, allow_synthetic=allow_synthetic)

    # Responses

    def _masked(self, vehicle: Vehicle, field: str, ciphertext: bytes | None) -> str | None:
        if ciphertext is None:
            return None
        try:
            return mask_identifier(self._cipher.decrypt(ciphertext, _context(vehicle.id, field)))
        except DecryptionError:
            logger.warning("vehicle_identifier_unreadable", extra={"vehicle_id": str(vehicle.id)})
            return MASK_PREFIX

    def _seal(self, vehicle_id: uuid.UUID, field: str, secret: SecretStr | None) -> bytes | None:
        if secret is None:
            return None
        return self._cipher.encrypt(secret.get_secret_value(), _context(vehicle_id, field))

    def _response(
        self, vehicle: Vehicle, request: VariantVerificationRequest | None
    ) -> VehicleResponse:
        verification = None
        if request is not None and vehicle.variant_status != VariantStatus.VERIFIED.value:
            verification = VehicleVerification(
                id=request.id,
                status=VariantRequestStatus(request.status),
                reason=VariantRequestReason(request.reason),
                selection=request.selection_json,
                details=request.details,
                review_note=request.review_note,
            )
        return VehicleResponse(
            id=vehicle.id,
            nickname=vehicle.nickname,
            mileage_km=vehicle.mileage_km,
            variant_id=vehicle.variant_id,
            variant_status=VariantStatus(vehicle.variant_status),
            variant=variant_summary(vehicle.variant) if vehicle.variant is not None else None,
            verification=verification,
            vin_masked=self._masked(vehicle, "vin", vehicle.vin_encrypted),
            plate_masked=self._masked(vehicle, "plate", vehicle.plate_encrypted),
            created_at=vehicle.created_at,
        )

    def present(self, vehicle: Vehicle) -> VehicleResponse:
        return self._response(vehicle, self._requests.latest_for([vehicle.id]).get(vehicle.id))

    # CRUD

    def list_vehicles(
        self, user: User, limit: int, offset: int
    ) -> tuple[list[VehicleResponse], int]:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        vehicles, total = self._repo.for_owner(user.id, limit, offset)
        latest = self._requests.latest_for([vehicle.id for vehicle in vehicles])
        return [self._response(vehicle, latest.get(vehicle.id)) for vehicle in vehicles], total

    def read(self, user: User, vehicle: Vehicle) -> VehicleResponse:
        return self.present(get_owned_or_404(vehicle, user))

    def _open_request(
        self,
        user: User,
        vehicle: Vehicle,
        reason: VariantRequestReason,
        selection: dict[str, Any],
        details: str | None,
    ) -> None:
        vehicle.variant = None
        vehicle.variant_id = None
        vehicle.variant_status = VariantStatus.PENDING.value
        self._requests.add(
            VariantVerificationRequest(
                vehicle_id=vehicle.id,
                requested_by_user_id=user.id,
                reason=reason.value,
                selection_json=selection,
                details=_scrub(details),
            )
        )

    def _cancel_pending(self, vehicle: Vehicle) -> None:
        for request in self._requests.pending_for(vehicle.id):
            request.status = VariantRequestStatus.CANCELLED.value
            request.reviewed_at = utcnow()

    def create(self, user: User, data: VehicleCreate) -> VehicleResponse:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        vehicle_id = uuid.uuid4()
        vehicle = Vehicle(
            id=vehicle_id,
            owner_user_id=user.id,
            nickname=data.nickname,
            mileage_km=data.mileage_km,
            vin_encrypted=self._seal(vehicle_id, "vin", data.vin),
            plate_encrypted=self._seal(vehicle_id, "plate", data.plate),
        )
        if data.variant_id is not None:
            variant = self._catalog.resolve_variant(data.variant_id, data)
            vehicle.variant = variant
            vehicle.variant_id = variant.id
            vehicle.variant_status = VariantStatus.VERIFIED.value
            self._repo.add(vehicle)
            self._db.flush()
        elif data.verification_reason is not None:
            selection = self._catalog.check_selection(data)
            vehicle.variant_status = VariantStatus.PENDING.value
            self._repo.add(vehicle)
            self._db.flush()
            self._open_request(
                user, vehicle, data.verification_reason, selection, data.verification_details
            )
        if data.mileage_km is not None:
            self._repo.add(
                VehicleMileageEntry(
                    vehicle_id=vehicle.id, mileage_km=data.mileage_km, recorded_by_user_id=user.id
                )
            )
        record_audit(
            self._db,
            AuditAction.VEHICLE_CREATED,
            actor_user_id=user.id,
            entity_type="vehicle",
            entity_id=vehicle.id,
            metadata={"variant_status": vehicle.variant_status},
        )
        self._db.commit()
        return self.present(vehicle)

    def _locked(self, user: User, vehicle: Vehicle) -> Vehicle:
        get_owned_or_404(vehicle, user)
        return get_owned_or_404(self._repo.lock(vehicle.id), user)

    def _update_mileage(self, user: User, vehicle: Vehicle, data: VehicleUpdate) -> None:
        new = data.mileage_km
        previous = vehicle.mileage_km
        if new is None or new == previous:
            return
        decreased = previous is not None and new < previous
        if decreased and not data.confirm_mileage_decrease:
            raise AppError(
                "mileage_decrease_confirmation_required",
                f"Yeni kilometre ({new}) mevcut değerden ({previous}) düşük. "
                "Devam etmek için onaylayın.",
                409,
            )
        vehicle.mileage_km = new
        self._repo.add(
            VehicleMileageEntry(
                vehicle_id=vehicle.id,
                mileage_km=new,
                previous_mileage_km=previous,
                decrease_confirmed=decreased,
                recorded_by_user_id=user.id,
            )
        )

    def _update_variant(self, user: User, vehicle: Vehicle, data: VehicleUpdate) -> None:
        selection = VariantSelection(make_id=data.make_id, model_id=data.model_id)
        if data.variant_id is not None:
            variant = self._catalog.resolve_variant(data.variant_id, selection)
            self._cancel_pending(vehicle)
            vehicle.variant = variant
            vehicle.variant_id = variant.id
            vehicle.variant_status = VariantStatus.VERIFIED.value
        elif data.verification_reason is not None:
            snapshot = self._catalog.check_selection(selection)
            self._cancel_pending(vehicle)
            self._open_request(
                user, vehicle, data.verification_reason, snapshot, data.verification_details
            )

    def update(self, user: User, vehicle: Vehicle, data: VehicleUpdate) -> VehicleResponse:
        vehicle = self._locked(user, vehicle)
        fields = data.model_fields_set - {"confirm_mileage_decrease"}
        self._update_mileage(user, vehicle, data)
        self._update_variant(user, vehicle, data)
        if "nickname" in fields:
            vehicle.nickname = data.nickname
        if "vin" in fields:
            vehicle.vin_encrypted = self._seal(vehicle.id, "vin", data.vin)
        if "plate" in fields:
            vehicle.plate_encrypted = self._seal(vehicle.id, "plate", data.plate)
        if fields:
            record_audit(
                self._db,
                AuditAction.VEHICLE_UPDATED,
                actor_user_id=user.id,
                entity_type="vehicle",
                entity_id=vehicle.id,
                metadata={"fields": sorted(fields)},
            )
        self._db.commit()
        return self.present(vehicle)

    def delete(self, user: User, vehicle: Vehicle) -> None:
        vehicle = self._locked(user, vehicle)
        keys = DiagnosticRepository(self._db).storage_keys_for_vehicle(vehicle.id)
        record_audit(
            self._db,
            AuditAction.VEHICLE_DELETED,
            actor_user_id=user.id,
            entity_type="vehicle",
            entity_id=vehicle.id,
        )
        AnalyticsRecorder(self._db).forget_vehicle(user.id, vehicle.id)
        self._repo.delete(vehicle)
        self._db.commit()
        if self._storage is not None:
            discard_objects(self._storage, keys)

    # History

    def mileage_history(
        self, user: User, vehicle: Vehicle, limit: int, offset: int
    ) -> tuple[list[VehicleMileageEntry], int]:
        get_owned_or_404(vehicle, user)
        return self._repo.mileage_history(vehicle.id, limit, offset)

    def maintenance(
        self, user: User, vehicle: Vehicle, limit: int, offset: int
    ) -> tuple[list[MaintenanceResponse], int]:
        get_owned_or_404(vehicle, user)
        rows, total = self._repo.maintenance(vehicle.id, limit, offset)
        known = self._chronic.by_fault({row.fault_id for row in rows if row.fault_id is not None})
        return [
            MaintenanceResponse.model_validate(row).model_copy(
                update={"chronic_fault": known.get(row.fault_id) if row.fault_id else None}
            )
            for row in rows
        ], total

    def add_maintenance(
        self, user: User, vehicle: Vehicle, data: MaintenanceCreate
    ) -> MaintenanceRecord:
        get_owned_or_404(vehicle, user)
        record = MaintenanceRecord(
            id=uuid.uuid4(),
            vehicle_id=vehicle.id,
            performed_on=data.performed_on,
            mileage_km=data.mileage_km,
            maintenance_type=data.maintenance_type.value,
            notes=data.notes,
        )
        self._repo.add(record)
        record_audit(
            self._db,
            AuditAction.MAINTENANCE_ADDED,
            actor_user_id=user.id,
            entity_type="maintenance_record",
            entity_id=record.id,
            metadata={"vehicle_id": str(vehicle.id)},
        )
        self._db.commit()
        return record

    def delete_maintenance(self, user: User, vehicle: Vehicle, record_id: uuid.UUID) -> None:
        get_owned_or_404(vehicle, user)
        record = self._repo.maintenance_record(record_id)
        if record is None or record.vehicle_id != vehicle.id:
            raise not_found()
        record_audit(
            self._db,
            AuditAction.MAINTENANCE_DELETED,
            actor_user_id=user.id,
            entity_type="maintenance_record",
            entity_id=record.id,
            metadata={"vehicle_id": str(vehicle.id)},
        )
        self._repo.delete(record)
        self._db.commit()

    # VIN decoding

    @property
    def vin_decoder_enabled(self) -> bool:
        return self._decoder.enabled

    def decode_vin(self, user: User, vin: SecretStr) -> VinDecodeResponse:
        """Return a suggestion only; nothing is stored or applied."""
        ensure_role(user, RoleName.VEHICLE_OWNER)
        if not self._decoder.enabled:
            return VinDecodeResponse(enabled=False, suggestion=None, candidates=[])
        try:
            suggestion = self._decoder.decode(vin.get_secret_value())
        except VinDecoderError:
            raise AppError(
                "vin_decoder_unavailable", "VIN çözümleme şu anda kullanılamıyor.", 503
            ) from None
        if suggestion is None:
            return VinDecodeResponse(enabled=True, suggestion=None, candidates=[])
        return VinDecodeResponse(
            enabled=True, suggestion=suggestion, candidates=self._candidates(suggestion)
        )

    def _candidates(self, suggestion: VinSuggestion) -> list[VehicleVariantSummary]:
        if suggestion.make is None or suggestion.model is None or suggestion.model_year is None:
            return []
        make_key, model_key = catalog_key(suggestion.make), catalog_key(suggestion.model)
        repo = CatalogRepository(self._db)
        make = next((m for m in repo.all_makes() if catalog_key(m.name) == make_key), None)
        if make is None:
            return []
        model = next((m for m in repo.models_of(make.id) if catalog_key(m.name) == model_key), None)
        if model is None:
            return []
        criteria = suggestion.model_dump(exclude_none=True, exclude={"make", "model", "model_year"})
        matches = [
            variant
            for variant in repo.variants_for_year(model.id, suggestion.model_year)
            if all(
                catalog_key(str(getattr(variant, k))) == catalog_key(str(v))
                for k, v in criteria.items()
            )
        ]
        return [variant_summary(variant) for variant in matches[:_MAX_CANDIDATES]]
