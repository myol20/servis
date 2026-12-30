from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Akıllı Oto Servis API"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "oto_servis"
    postgres_user: str = "oto_servis"
    postgres_password: SecretStr = SecretStr("")
    db_connect_timeout: int = Field(default=3, ge=1, le=30)

    cors_origins: list[str] = ["http://localhost:3000"]

    session_cookie_name: str = "oto_session"
    session_cookie_secure: bool = True
    session_cookie_samesite: Literal["lax", "strict"] = "lax"
    session_ttl_minutes: int = Field(default=720, ge=5, le=10080)
    session_idle_minutes: int = Field(default=120, ge=5, le=10080)

    password_reset_ttl_minutes: int = Field(default=30, ge=5, le=1440)
    password_reset_url: str = "http://localhost:3000/sifre-sifirla"  # noqa: S105

    argon2_time_cost: int = Field(default=3, ge=1)
    argon2_memory_cost: int = Field(default=65536, ge=8)
    argon2_parallelism: int = Field(default=4, ge=1)

    rate_limit_window_seconds: int = Field(default=900, ge=1)
    login_max_failures_per_pair: int = Field(default=5, ge=1)
    login_max_failures_per_account: int = Field(default=10, ge=1)
    login_max_failures_per_ip: int = Field(default=30, ge=1)
    register_max_per_ip: int = Field(default=10, ge=1)
    forgot_password_max_per_ip: int = Field(default=10, ge=1)
    forgot_password_max_per_account: int = Field(default=3, ge=1)
    reset_password_max_per_ip: int = Field(default=10, ge=1)
    vehicle_writes_max_per_user: int = Field(default=300, ge=1)
    vin_decode_max_per_user: int = Field(default=10, ge=1)
    catalog_import_max_per_user: int = Field(default=60, ge=1)
    case_writes_max_per_user: int = Field(default=300, ge=1)
    questions_max_per_user: int = Field(default=60, ge=1)
    attachment_uploads_max_per_user: int = Field(default=60, ge=1)
    knowledge_writes_max_per_user: int = Field(default=300, ge=1)
    # Optional path to an alternative diagnosis engine configuration.
    diagnosis_config_path: str = ""

    attachment_storage_dir: str = "uploads/case-attachments"
    attachment_max_bytes: int = Field(default=10 * 1024 * 1024, ge=1, le=50 * 1024 * 1024)
    attachment_max_per_case: int = Field(default=10, ge=1, le=50)
    attachment_url_ttl_seconds: int = Field(default=300, ge=10, le=3600)
    # HMAC key for signed attachment URLs; at least 32 characters.
    attachment_signing_key: SecretStr = SecretStr("")

    # Base64-encoded 32-byte AES-256 key for VIN and plate.
    vehicle_data_encryption_key: SecretStr = SecretStr("")

    vin_decoder_provider: Literal["none", "http"] = "none"
    vin_decoder_url: str = ""
    vin_decoder_api_key: SecretStr = SecretStr("")
    vin_decoder_timeout_seconds: float = Field(default=5.0, gt=0, le=30)

    service_searches_max_per_user: int = Field(default=300, ge=1)
    service_writes_max_per_user: int = Field(default=300, ge=1)
    appointment_writes_max_per_user: int = Field(default=60, ge=1)
    service_document_storage_dir: str = "uploads/service-documents"
    service_document_max_per_application: int = Field(default=10, ge=1, le=50)
    # "auto" uses fixture coordinates in development/test and no geocoder elsewhere.
    geocoder_provider: Literal["auto", "none", "fixture"] = "auto"
    sms_provider: Literal["auto", "none", "fake"] = "auto"
    phone_verification_ttl_seconds: int = Field(default=600, ge=60, le=3600)
    phone_verification_max_attempts: int = Field(default=5, ge=1, le=10)
    phone_verification_max_per_user: int = Field(default=5, ge=1)
    phone_verification_max_per_phone: int = Field(default=3, ge=1)
    phone_verification_max_total: int = Field(default=200, ge=1)
    # OD-16 keeps sponsored listings off in the MVP; unset enables them only in development/test.
    sponsored_listings_enabled: bool | None = None
    service_utc_offset_minutes: int = Field(default=180, ge=-720, le=840)
    appointment_max_days_ahead: int = Field(default=60, ge=1, le=365)

    mechanic_writes_max_per_user: int = Field(default=300, ge=1)
    case_messages_max_per_user: int = Field(default=60, ge=1)
    case_messages_max_per_assignment: int = Field(default=30, ge=1)

    feedback_writes_max_per_user: int = Field(default=300, ge=1)
    analytics_writes_max_per_user: int = Field(default=120, ge=1)
    # HMAC salt for ML export pseudonyms; at least 32 characters.
    ml_export_salt: SecretStr = SecretStr("")
    # Optional path to an alternative ML readiness configuration.
    ml_readiness_config_path: str = ""

    # Staff roles must pass TOTP before using the API. May only be disabled in development/test.
    mfa_enforced: bool = True
    mfa_max_failures_per_user: int = Field(default=5, ge=1, le=20)
    mfa_issuer: str = "Akilli Oto Servis"

    # "auto" uses ClamAV when CLAMAV_HOST is set; otherwise a signature-only scanner in
    # development/test. Outside development/test ClamAV is mandatory.
    malware_scanner: Literal["auto", "clamav", "signature"] = "auto"
    clamav_host: str = ""
    clamav_port: int = Field(default=3310, ge=1, le=65535)
    clamav_timeout_seconds: float = Field(default=15.0, gt=0, le=120)

    hsts_max_age_seconds: int = Field(default=31_536_000, ge=0)
    # Lets the VIN decoder reach loopback/private hosts; development/test only.
    outbound_allow_private_hosts: bool = False

    privacy_exports_max_per_user: int = Field(default=5, ge=1)
    account_deletion_max_per_user: int = Field(default=5, ge=1)

    # Base64-encoded 32-byte AES-256 key for encrypted database backups.
    backup_encryption_key: SecretStr = SecretStr("")
    # Directory holding pg_dump and pg_restore; empty means PATH.
    pg_bin_dir: str = ""

    @model_validator(mode="after")
    def _enforce_production_security(self) -> Self:
        if self.environment in {"development", "test"}:
            return self
        if not self.mfa_enforced:
            raise ValueError("mfa_enforced must be enabled outside development/test")
        if self.malware_scanner == "signature":
            raise ValueError("The signature-only scanner is only allowed in development/test")
        if self.outbound_allow_private_hosts:
            raise ValueError("outbound_allow_private_hosts is only allowed in development/test")
        if self.hsts_max_age_seconds < 15_552_000:
            raise ValueError("hsts_max_age_seconds must be at least 180 days")
        if not self.session_cookie_secure:
            raise ValueError("session_cookie_secure must be enabled outside development/test")
        if self.argon2_memory_cost < 19456 or self.argon2_time_cost < 2:
            raise ValueError("Argon2id parameters are below the OWASP minimum")
        if "*" in self.cors_origins:
            raise ValueError("Wildcard CORS origin is not allowed with credentialed sessions")
        if self.geocoder_provider == "fixture" or self.sms_provider == "fake":
            raise ValueError("Fixture adapters are only allowed in development/test")
        return self

    @property
    def is_development(self) -> bool:
        return self.environment in {"development", "test"}

    @property
    def sponsored_listings(self) -> bool:
        if self.sponsored_listings_enabled is None:
            return self.is_development
        return self.sponsored_listings_enabled

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value() or None,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
