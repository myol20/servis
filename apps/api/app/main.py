from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import Engine

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.db import build_engine
from app.core.encryption import build_field_cipher
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import REQUEST_ID_HEADER, CsrfOriginMiddleware, RequestContextMiddleware
from app.core.rate_limit import RateLimiter
from app.core.security import PasswordHasher
from app.schemas.error import ErrorResponse
from app.services.attachments import build_url_signer
from app.services.diagnosis import DiagnosisEngine, default_config, load_config
from app.services.email import EmailSender, build_email_sender
from app.services.geocoding import build_geocoder
from app.services.malware import build_scanner
from app.services.sms import build_code_hasher, build_sms_sender
from app.services.storage import LocalAttachmentStorage, ScannedStorage, build_attachment_storage
from app.services.vin_decoder import VinDecoder, build_vin_decoder
from app.triage import default_engine


def create_app(
    settings: Settings | None = None,
    engine: Engine | None = None,
    email_sender: EmailSender | None = None,
    vin_decoder: VinDecoder | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    engine = engine or build_engine(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
        openapi_url="/openapi.json" if settings.is_development else None,
        responses={422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.password_hasher = PasswordHasher(settings)
    app.state.rate_limiter = RateLimiter(settings.rate_limit_window_seconds)
    app.state.email_sender = email_sender or build_email_sender(settings.environment)
    app.state.field_cipher = build_field_cipher(settings)
    app.state.vin_decoder = vin_decoder or build_vin_decoder(settings)
    # Loading the rule set at startup fails fast on an invalid or unsafe configuration.
    app.state.triage_engine = default_engine()
    app.state.diagnosis_engine = DiagnosisEngine(
        app.state.triage_engine,
        load_config(Path(settings.diagnosis_config_path))
        if settings.diagnosis_config_path
        else default_config(),
        allow_synthetic=settings.environment in {"development", "test"},
    )
    app.state.malware_scanner = build_scanner(settings)
    app.state.attachment_storage = build_attachment_storage(settings, app.state.malware_scanner)
    app.state.url_signer = build_url_signer(settings)
    app.state.geocoder = build_geocoder(settings)
    app.state.sms_sender = build_sms_sender(settings)
    app.state.code_hasher = build_code_hasher(settings)
    app.state.document_storage = ScannedStorage(
        LocalAttachmentStorage(Path(settings.service_document_storage_dir)),
        app.state.malware_scanner,
    )

    register_error_handlers(app)
    app.include_router(api_router)

    app.add_middleware(CsrfOriginMiddleware, allowed_origins=settings.cors_origins)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[REQUEST_ID_HEADER],
    )
    app.add_middleware(RequestContextMiddleware, hsts_max_age=settings.hsts_max_age_seconds)
    return app


app = create_app()
