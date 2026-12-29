import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import AppError, not_found
from app.models import VehicleMake, VehicleModel, VehicleVariant
from app.models.vehicle import VARIANT_IDENTITY_FIELDS, catalog_key, variant_identity
from app.repositories.vehicle import CatalogRepository
from app.schemas.vehicle import (
    CatalogEntry,
    VariantResponse,
    VariantSelection,
    VehicleVariantSummary,
)


def invalid(code: str, message: str) -> AppError:
    return AppError(code, message, 422)


def variant_summary(variant: VehicleVariant) -> VehicleVariantSummary:
    model = variant.model
    return VehicleVariantSummary(
        **VariantResponse.model_validate(variant).model_dump(),
        make_id=model.make_id,
        make_name=model.make.name,
        model_name=model.name,
    )


def _same(left: Any, right: Any) -> bool:
    if isinstance(left, str) and isinstance(right, str):
        return catalog_key(left) == catalog_key(right)
    return bool(left == right)


class CatalogService:
    def __init__(self, db: Session) -> None:
        self._repo = CatalogRepository(db)

    def makes(self, limit: int, offset: int) -> tuple[list[VehicleMake], int]:
        return self._repo.makes(limit, offset)

    def models(self, make_id: uuid.UUID, limit: int, offset: int) -> tuple[list[VehicleModel], int]:
        if self._repo.make(make_id) is None:
            raise not_found()
        return self._repo.models(make_id, limit, offset)

    def variants(
        self, model_id: uuid.UUID, year: int | None, limit: int, offset: int
    ) -> tuple[list[VehicleVariant], int]:
        if self._repo.model(model_id) is None:
            raise not_found()
        return self._repo.variants(model_id, year, limit, offset)

    def check_selection(self, selection: VariantSelection) -> dict[str, Any]:
        """Validate a (possibly partial) hierarchy selection and return a snapshot."""
        make = None
        model = None
        if selection.make_id is not None:
            make = self._repo.make(selection.make_id)
            if make is None:
                raise invalid("unknown_make", "Seçilen marka katalogda bulunamadı.")
        if selection.model_id is not None:
            model = self._repo.model(selection.model_id)
            if model is None:
                raise invalid("unknown_model", "Seçilen model katalogda bulunamadı.")
            if make is not None and model.make_id != make.id:
                raise invalid("model_make_mismatch", "Seçilen model bu markaya ait değil.")
            make = make or model.make

        snapshot: dict[str, Any] = {}
        if make is not None:
            snapshot.update(make_id=str(make.id), make_name=make.name)
        if model is not None:
            snapshot.update(model_id=str(model.id), model_name=model.name)
        for field in VARIANT_IDENTITY_FIELDS:
            value = getattr(selection, field)
            if value is not None:
                snapshot[field] = value
        return snapshot

    def resolve_variant(self, variant_id: uuid.UUID, selection: VariantSelection) -> VehicleVariant:
        self.check_selection(selection)
        variant = self._repo.variant(variant_id)
        if variant is None:
            raise invalid("unknown_variant", "Seçilen varyant katalogda bulunamadı.")
        model = variant.model
        if selection.make_id is not None and model.make_id != selection.make_id:
            raise invalid("model_make_mismatch", "Seçilen model bu markaya ait değil.")
        if selection.model_id is not None and model.id != selection.model_id:
            raise invalid("variant_model_mismatch", "Seçilen varyant bu modele ait değil.")
        for field in VARIANT_IDENTITY_FIELDS:
            value = getattr(selection, field)
            if value is not None and not _same(value, getattr(variant, field)):
                raise invalid(
                    "variant_selection_mismatch", "Seçilen varyant girilen bilgilerle uyuşmuyor."
                )
        return variant


class CatalogWriter:
    """Adds catalog entries, reusing existing makes and models."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._repo = CatalogRepository(db)
        self._makes = {catalog_key(make.name): make for make in self._repo.all_makes()}
        self._models: dict[uuid.UUID, dict[str, VehicleModel]] = {}
        self._identities: dict[uuid.UUID, set[str]] = {}

    def _models_of(self, make: VehicleMake) -> dict[str, VehicleModel]:
        if make.id not in self._models:
            self._models[make.id] = {
                catalog_key(model.name): model for model in self._repo.models_of(make.id)
            }
        return self._models[make.id]

    def _identities_of(self, model: VehicleModel) -> set[str]:
        if model.id not in self._identities:
            self._identities[model.id] = self._repo.identity_keys(model.id)
        return self._identities[model.id]

    def exists(self, entry: CatalogEntry) -> bool:
        make = self._makes.get(catalog_key(entry.make))
        if make is None:
            return False
        model = self._models_of(make).get(catalog_key(entry.model))
        if model is None:
            return False
        return variant_identity(entry.model_dump()) in self._identities_of(model)

    def add(self, entry: CatalogEntry) -> VehicleVariant:
        make_key = catalog_key(entry.make)
        make = self._makes.get(make_key)
        if make is None:
            make = VehicleMake(id=uuid.uuid4(), name=entry.make, country=entry.country)
            self._db.add(make)
            self._makes[make_key] = make
            self._models[make.id] = {}

        models = self._models_of(make)
        model_key = catalog_key(entry.model)
        model = models.get(model_key)
        if model is None:
            model = VehicleModel(id=uuid.uuid4(), make=make, name=entry.model)
            self._db.add(model)
            models[model_key] = model
            self._identities[model.id] = set()

        values = entry.model_dump(include={*VARIANT_IDENTITY_FIELDS, "notes"})
        variant = VehicleVariant(id=uuid.uuid4(), model=model, **values)
        self._db.add(variant)
        self._identities_of(model).add(variant_identity(values))
        return variant
