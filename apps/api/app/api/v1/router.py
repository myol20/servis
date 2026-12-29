from fastapi import APIRouter

from app.api.v1 import (
    admin,
    admin_catalog,
    admin_knowledge,
    auth,
    diagnostic_cases,
    health,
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
api_router.include_router(diagnostic_cases.router)
