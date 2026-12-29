from fastapi import Request

from app.repositories.health import HealthRepository
from app.services.health import HealthService


def get_health_service(request: Request) -> HealthService:
    state = request.app.state
    return HealthService(HealthRepository(state.engine), state.settings.app_version)
