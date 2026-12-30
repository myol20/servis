from fastapi import APIRouter

from app.api.v1 import (
    admin,
    admin_catalog,
    admin_knowledge,
    analytics,
    appointments,
    ask,
    auth,
    diagnostic_cases,
    feedback,
    health,
    mechanic,
    privacy,
    service_management,
    services,
    vehicle_catalog,
    vehicles,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(admin_catalog.router)
api_router.include_router(admin_knowledge.router)
api_router.include_router(vehicle_catalog.router)
api_router.include_router(vehicles.router)
api_router.include_router(ask.router)
api_router.include_router(diagnostic_cases.router)
api_router.include_router(services.router)
api_router.include_router(service_management.router)
api_router.include_router(appointments.router)
api_router.include_router(mechanic.router)
api_router.include_router(feedback.router)
api_router.include_router(privacy.router)
api_router.include_router(analytics.router)
