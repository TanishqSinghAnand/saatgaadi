"""Application settings (12-factor: everything comes from environment variables)."""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[4]
_DEV_JWT_SECRET = "dev-only-insecure-jwt-secret-change-me-0123456789"

log = logging.getLogger("disasteros.config")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = Field(default="development", description="development | test | production")
    database_url: str = "sqlite:///./disasteros.db"
    jwt_secret: str = _DEV_JWT_SECRET
    jwt_access_ttl_min: int = 60
    jwt_refresh_ttl_days: int = 30
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Demo / simulation - enables the failure simulator and demo reset endpoints.
    demo_mode: bool = True
    # Password for the seeded demo accounts. Unset = the published development password, which
    # the API refuses to use in production.
    demo_password: str | None = None
    run_migrations_on_start: bool = True
    seed_on_start: bool = True
    simulation_autorun_interval_s: float = 6.0

    # Optional AI provider. Without a key the deterministic rule engine is used.
    ai_provider: str = "none"  # none | anthropic
    ai_api_key: str | None = None
    ai_model: str | None = None
    ai_base_url: str | None = None
    ai_timeout_s: float = 8.0

    # Object storage for media (local filesystem in development, S3-compatible in production).
    storage_backend: str = "local"  # local | s3
    storage_local_dir: str = "./storage"
    storage_endpoint: str | None = None
    storage_access_key: str | None = None
    storage_secret_key: str | None = None
    storage_bucket: str | None = None
    max_upload_mb: int = 8

    # Map + routing.
    map_config: str | None = None  # JSON, e.g. {"tileUrl": "...", "attribution": "..."}
    osrm_url: str | None = None

    # Official alert feed (CAP 1.2 XML/Atom). Only point this at an authorised feed.
    alert_feed_url: str | None = None

    data_dir: str = str(REPO_ROOT / "data")
    auth_rate_limit_per_min: int = 20
    public_rate_limit_per_min: int = 120
    log_level: str = "INFO"

    @field_validator("database_url")
    @classmethod
    def _normalise_db_url(cls, v: str) -> str:
        # Managed providers often hand out postgres:// URLs; SQLAlchemy + psycopg3 needs this form.
        if v.startswith("postgres://"):
            v = "postgresql+psycopg://" + v[len("postgres://") :]
        elif v.startswith("postgresql://"):
            v = "postgresql+psycopg://" + v[len("postgresql://") :]
        return v

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def data_path(self) -> Path:
        return Path(self.data_dir)

    @property
    def map_config_dict(self) -> dict[str, Any]:
        if not self.map_config:
            return {}
        try:
            value = json.loads(self.map_config)
            return value if isinstance(value, dict) else {}
        except json.JSONDecodeError:
            log.warning("MAP_CONFIG is not valid JSON; ignoring")
            return {}

    def validate_for_runtime(self) -> None:
        if self.is_production and self.jwt_secret == _DEV_JWT_SECRET:
            raise RuntimeError("JWT_SECRET must be set to a strong random value in production")
        if self.is_production and len(self.jwt_secret) < 32:
            raise RuntimeError("JWT_SECRET must be at least 32 characters in production")
        if self.is_production and (self.demo_mode or self.seed_on_start) and not self.demo_password:
            raise RuntimeError(
                "demo accounts would use the published development password: set DEMO_PASSWORD to a private "
                "value, or set DEMO_MODE=false and SEED_ON_START=false in production"
            )
        if self.is_production and self.demo_password and len(self.demo_password) < 12:
            raise RuntimeError("DEMO_PASSWORD must be at least 12 characters in production")
        if self.jwt_secret == _DEV_JWT_SECRET and self.app_env != "test":
            log.warning("Using the development JWT secret - never do this in production")


@lru_cache
def get_settings() -> Settings:
    return Settings()
