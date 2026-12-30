import logging
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import BackgroundTasks, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import not_found
from app.core.rate_limit import Limit, RateLimiter
from app.models import AuthSession, Base, RoleName, User
from app.repositories.health import HealthRepository
from app.repositories.resources import ResourceRepository
from app.schemas.vehicle import Page
from app.services.access import ensure_role, get_owned_or_404
from app.services.admin import AdminService
from app.services.analytics import AnalyticsService
from app.services.appointments import AppointmentService
from app.services.ask import AskService
from app.services.auth import AuthService
from app.services.case_handover import CaseHandoverService
from app.services.catalog import CatalogService
from app.services.catalog_import import CatalogImportService
from app.services.chronic import ChronicFaults
from app.services.diagnosis.service import EvaluationService
from app.services.diagnostic import DiagnosticService
from app.services.email import EmailMessage, EmailSender
from app.services.feedback import FeedbackService
from app.services.health import HealthService
from app.services.knowledge import KnowledgeService
from app.services.mechanics import MechanicService
from app.services.mfa import MfaService, ensure_mfa
from app.services.privacy import PrivacyService
from app.services.service_network import ServiceNetworkService
from app.services.service_search import ServiceSearchService
from app.services.variant_review import VariantReviewService
from app.services.vehicle import VehicleService

logger = logging.getLogger(__name__)


def get_health_service(request: Request) -> HealthService:
    state = request.app.state
    return HealthService(HealthRepository(state.engine), state.settings.app_version)


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_db(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine, expire_on_commit=False) as db:
        yield db


AppSettings = Annotated[Settings, Depends(get_app_settings)]
DbSession = Annotated[Session, Depends(get_db)]


def get_client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


ClientIp = Annotated[str, Depends(get_client_ip)]


def _send_email(sender: EmailSender, message: EmailMessage) -> None:
    try:
        sender.send(message)
    except Exception as exc:
        logger.error("email_delivery_failed", extra={"error_type": type(exc).__name__})


def get_auth_service(
    request: Request, db: DbSession, settings: AppSettings, background: BackgroundTasks
) -> AuthService:
    state = request.app.state
    sender: EmailSender = state.email_sender

    def dispatch(message: EmailMessage) -> None:
        background.add_task(_send_email, sender, message)

    return AuthService(db, settings, state.password_hasher, state.rate_limiter, dispatch)


Auth = Annotated[AuthService, Depends(get_auth_service)]


def get_admin_service(db: DbSession) -> AdminService:
    return AdminService(db)


Admin = Annotated[AdminService, Depends(get_admin_service)]


def get_catalog_service(db: DbSession) -> CatalogService:
    return CatalogService(db)


def get_catalog_import_service(db: DbSession) -> CatalogImportService:
    return CatalogImportService(db)


def get_variant_review_service(db: DbSession) -> VariantReviewService:
    return VariantReviewService(db)


def get_vehicle_service(request: Request, db: DbSession) -> VehicleService:
    state = request.app.state
    return VehicleService(
        db,
        state.field_cipher,
        state.vin_decoder,
        state.attachment_storage,
        allow_synthetic=state.settings.is_development,
    )


def get_diagnostic_service(request: Request, db: DbSession) -> DiagnosticService:
    state = request.app.state
    return DiagnosticService(
        db, state.settings, state.triage_engine, state.attachment_storage, state.url_signer
    )


def get_knowledge_service(request: Request, db: DbSession) -> KnowledgeService:
    state = request.app.state
    return KnowledgeService(db, state.settings, state.triage_engine.rules)


Knowledge = Annotated[KnowledgeService, Depends(get_knowledge_service)]


def get_evaluation_service(
    request: Request, db: DbSession, knowledge: Knowledge
) -> EvaluationService:
    return EvaluationService(db, request.app.state.diagnosis_engine, knowledge)


def get_ask_service(
    request: Request, db: DbSession, settings: AppSettings, knowledge: Knowledge
) -> AskService:
    chronic = ChronicFaults(db, allow_synthetic=settings.is_development)
    return AskService(db, request.app.state.diagnosis_engine, knowledge, chronic)


Evaluations = Annotated[EvaluationService, Depends(get_evaluation_service)]
Questions = Annotated[AskService, Depends(get_ask_service)]
Catalog = Annotated[CatalogService, Depends(get_catalog_service)]
CatalogImport = Annotated[CatalogImportService, Depends(get_catalog_import_service)]
VariantReview = Annotated[VariantReviewService, Depends(get_variant_review_service)]
Vehicles = Annotated[VehicleService, Depends(get_vehicle_service)]
Diagnostics = Annotated[DiagnosticService, Depends(get_diagnostic_service)]


def get_service_search(request: Request, db: DbSession) -> ServiceSearchService:
    return ServiceSearchService(db, request.app.state.settings)


def get_service_network(request: Request, db: DbSession) -> ServiceNetworkService:
    state = request.app.state
    return ServiceNetworkService(
        db,
        state.settings,
        state.geocoder,
        state.sms_sender,
        state.code_hasher,
        state.document_storage,
        state.rate_limiter,
    )


def get_appointment_service(request: Request, db: DbSession) -> AppointmentService:
    state = request.app.state
    return AppointmentService(db, state.settings, state.triage_engine.rules)


ServiceSearch = Annotated[ServiceSearchService, Depends(get_service_search)]
ServiceNetwork = Annotated[ServiceNetworkService, Depends(get_service_network)]
Appointments = Annotated[AppointmentService, Depends(get_appointment_service)]


def get_mechanic_service(request: Request, db: DbSession) -> MechanicService:
    state = request.app.state
    return MechanicService(db, state.settings, state.document_storage)


def get_case_handover(request: Request, db: DbSession) -> CaseHandoverService:
    state = request.app.state
    return CaseHandoverService(
        db,
        state.settings,
        state.triage_engine.rules,
        state.attachment_storage,
        state.url_signer,
        state.rate_limiter,
    )


Mechanics = Annotated[MechanicService, Depends(get_mechanic_service)]
Handover = Annotated[CaseHandoverService, Depends(get_case_handover)]


def get_feedback_service(request: Request, db: DbSession) -> FeedbackService:
    state = request.app.state
    return FeedbackService(db, state.settings, state.triage_engine.rules)


Feedback = Annotated[FeedbackService, Depends(get_feedback_service)]


def get_analytics_service(db: DbSession) -> AnalyticsService:
    return AnalyticsService(db)


Analytics = Annotated[AnalyticsService, Depends(get_analytics_service)]


def get_mfa_service(request: Request, db: DbSession) -> MfaService:
    state = request.app.state
    return MfaService(
        db, state.settings, state.field_cipher, state.password_hasher, state.rate_limiter
    )


def get_privacy_service(request: Request, db: DbSession) -> PrivacyService:
    state = request.app.state
    return PrivacyService(
        db,
        state.settings,
        state.field_cipher,
        state.password_hasher,
        state.rate_limiter,
        state.attachment_storage,
        state.document_storage,
    )


Mfa = Annotated[MfaService, Depends(get_mfa_service)]
Privacy = Annotated[PrivacyService, Depends(get_privacy_service)]


@dataclass(frozen=True)
class Pagination:
    limit: int
    offset: int

    def wrap[T](self, items: list[T], total: int) -> Page[T]:
        return Page[T](items=items, total=total, limit=self.limit, offset=self.offset)


def get_pagination(
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Pagination:
    return Pagination(limit, offset)


Paging = Annotated[Pagination, Depends(get_pagination)]


def get_session_token(request: Request, settings: AppSettings) -> str | None:
    return request.cookies.get(settings.session_cookie_name)


SessionToken = Annotated[str | None, Depends(get_session_token)]


def get_current_session(token: SessionToken, auth: Auth) -> AuthSession:
    return auth.authenticate(token)


CurrentSession = Annotated[AuthSession, Depends(get_current_session)]


def require_role(*roles: RoleName, mfa: bool = True) -> Callable[[AuthSession, Settings], User]:
    """Dependency that admits users holding at least one of ``roles``.

    ``mfa=False`` is reserved for the endpoints needed to complete or leave a session.
    """
    if not roles:
        raise ValueError("require_role needs at least one role")

    def dependency(session: CurrentSession, settings: AppSettings) -> User:
        if mfa:
            ensure_mfa(settings, session)
        return ensure_role(session.user, *roles)

    dependency.required_roles = roles  # type: ignore[attr-defined]
    return dependency


def rate_limited(scope: str, setting: str, *roles: RoleName) -> Callable[..., User]:
    """``require_role`` plus a per-user limit taken from ``Settings.<setting>``."""
    role_check = require_role(*roles)

    def dependency(
        request: Request, settings: AppSettings, user: Annotated[User, Depends(role_check)]
    ) -> User:
        limiter: RateLimiter = request.app.state.rate_limiter
        limiter.consume(Limit(scope, str(user.id), getattr(settings, setting)))
        return user

    return dependency


def owned_resource[T: Base](model: type[T], path_param: str, *roles: RoleName) -> Callable[..., T]:
    """Dependency loading ``model`` by path parameter and enforcing ownership."""
    role_check = require_role(*roles)

    def dependency(
        request: Request, db: DbSession, user: Annotated[User, Depends(role_check)]
    ) -> T:
        try:
            resource_id = uuid.UUID(str(request.path_params.get(path_param, "")))
        except ValueError:
            raise not_found() from None
        return get_owned_or_404(ResourceRepository(db).get(model, resource_id), user)

    return dependency
