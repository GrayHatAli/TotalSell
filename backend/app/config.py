from functools import lru_cache
from typing import Literal

from pydantic import AnyHttpUrl, Field, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_JWT_SECRETS = {"change-this-development-secret", "replace-with-a-long-random-secret"}
INSECURE_ADMIN_PASSWORDS = {"ChangeMe123!"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "TotalSell"
    environment: Literal["development", "test", "production"] = "development"
    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+psycopg://totalsell:totalsell@db:5432/totalsell"

    jwt_secret_key: str = Field(default="change-this-development-secret", min_length=16)
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    refresh_token_days: int = 30

    # Failed logins per email+client before the pair is locked out for a while.
    login_max_failures: int = 5
    login_lockout_seconds: int = 60

    # Audit rows older than this are deleted at startup and once a day after.
    audit_retention_days: int = 90

    # Report exports and invoice PDFs one user may download per minute.
    export_max_per_minute: int = 20

    admin_email: str = "admin@example.com"
    admin_password: str = Field(default="ChangeMe123!", min_length=8)

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Optional API key for the barcodeNest.com fallback lookup service.
    # When empty, only Open Food Facts is used for online product lookups.
    barcodenest_api_key: str | None = None

    @computed_field
    @property
    def cors_origin_list(self) -> list[str | AnyHttpUrl]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def _reject_insecure_production_defaults(self) -> "Settings":
        if self.environment != "production":
            return self
        if self.jwt_secret_key in INSECURE_JWT_SECRETS:
            raise ValueError("JWT_SECRET_KEY must be set to a long random value in production")
        if self.admin_password in INSECURE_ADMIN_PASSWORDS:
            raise ValueError("ADMIN_PASSWORD must be changed from the default in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()

