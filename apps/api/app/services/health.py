import logging

from sqlalchemy.exc import SQLAlchemyError

from app.repositories.health import HealthRepository
from app.schemas.health import HealthResponse

logger = logging.getLogger(__name__)


class HealthService:
    def __init__(self, repository: HealthRepository, version: str) -> None:
        self._repository = repository
        self._version = version

    def check(self) -> HealthResponse:
        try:
            self._repository.ping()
        except (SQLAlchemyError, OSError) as exc:
            logger.warning("database_unavailable", extra={"error_type": type(exc).__name__})
            return HealthResponse(status="degraded", version=self._version, db="unavailable")
        return HealthResponse(status="ok", version=self._version, db="ok")
