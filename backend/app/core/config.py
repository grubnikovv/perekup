"""Application settings loaded from environment variables (see .env.example)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_base_url: str = "http://localhost:8080"
    secret_key: SecretStr = SecretStr("dev-insecure-secret-key-change-me-dev-insecure-secret-key-change-me")
    pii_hmac_pepper: SecretStr = SecretStr("dev-insecure-pepper")
    log_level: str = "INFO"
    demo_mode_enabled: bool = True

    access_token_ttl_min: int = 15
    refresh_token_ttl_days: int = 30
    email_token_ttl_hours: int = 48
    password_reset_ttl_min: int = 60
    invite_ttl_days: int = 7
    auth_require_email_verification: bool = True
    cookie_secure: bool = False

    database_url: str = "postgresql+asyncpg://perekup:perekup@localhost:5432/perekup"
    db_echo: bool = False
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"

    s3_endpoint_url: str | None = "http://localhost:9000"
    s3_region: str = "ru-central1"
    s3_bucket: str = "perekup"
    s3_access_key_id: str = "perekup"
    s3_secret_access_key: SecretStr = SecretStr("perekup-secret")

    email_backend: Literal["smtp", "celery", "memory", "console"] = "celery"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    smtp_use_tls: bool = False
    smtp_from: str = "PEREKUP.RF <no-reply@perekup.local>"

    # ГИС Торги: off until verified from a server in Russia (docs/INTEGRATIONS.md).
    source_torgi_enabled: bool = False
    source_torgi_base_url: str = "https://torgi.gov.ru"
    source_torgi_params: str = '{"catCode": "2"}'  # JSON with extra query params (category: transport)

    import_max_rows: int = 5000
    import_inline_max_rows: int = 300  # bigger files are processed by the Celery worker
    tasks_inline: bool = False  # tests/dev: run background jobs inside the request
    import_max_bytes: int = 10 * 1024 * 1024

    rate_limit_enabled: bool = True
    rate_limit_login_per_min: int = Field(default=10, ge=1)
    rate_limit_register_per_min: int = Field(default=5, ge=1)
    rate_limit_password_per_min: int = Field(default=5, ge=1)

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
