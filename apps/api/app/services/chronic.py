"""Links past records to published faults of the knowledge base.

Only a fault recorded by a mechanic or stored on a maintenance record counts. Engine
suggestions are never treated as history.
"""

import uuid
from collections.abc import Collection

from sqlalchemy.orm import Session

from app.repositories.knowledge import KnowledgeRepository
from app.repositories.mechanic import MechanicRepository
from app.repositories.vehicle import VehicleRepository
from app.schemas.chronic import ChronicFault


class ChronicFaults:
    def __init__(self, db: Session, *, allow_synthetic: bool) -> None:
        self._knowledge = KnowledgeRepository(db)
        self._outcomes = MechanicRepository(db)
        self._vehicles = VehicleRepository(db)
        self._allow_synthetic = allow_synthetic

    def by_fault(self, fault_ids: Collection[uuid.UUID]) -> dict[uuid.UUID, ChronicFault]:
        """Faults that are still published; withdrawn knowledge is not shown."""
        if not fault_ids:
            return {}
        return {
            version.fault_id: ChronicFault(
                fault_id=version.fault_id,
                title=version.content_json["title"],
                note=version.content_json["description"],
                is_synthetic=bool(version.content_json.get("is_synthetic")),
            )
            for version in self._knowledge.live_versions()
            if version.fault_id in fault_ids
            and (self._allow_synthetic or not version.content_json.get("is_synthetic"))
        }

    def by_case(self, case_ids: Collection[uuid.UUID]) -> dict[uuid.UUID, ChronicFault]:
        recorded = self._outcomes.recorded_faults(case_ids)
        known = self.by_fault(set(recorded.values()))
        return {case_id: known[fault] for case_id, fault in recorded.items() if fault in known}

    def seen_on_vehicle(self, vehicle_id: uuid.UUID) -> frozenset[uuid.UUID]:
        return frozenset(self._vehicles.maintenance_faults(vehicle_id)) | frozenset(
            self._outcomes.vehicle_faults(vehicle_id)
        )
