"""
NeuroCity Backend — Central Configuration
==========================================
Reads all settings from the .env file at project root.
Uses Pydantic Settings for type-safe environment variable loading.

Usage in any backend module:
    from app.core.config import settings
    print(settings.DATABASE_URL)
"""

import secrets
from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator, model_validator
from pathlib import Path

# Project root is two levels up from this file:
# this file  = backend/app/core/config.py
# .parent    = backend/app/core
# .parent x2 = backend/app
# .parent x3 = backend
# .parent x4 = F:\Project 1  (project root)
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent

# Placeholder secrets that must never reach production. Kept at module level
# rather than on the Settings class, because Pydantic v2 treats leading-
# underscore class attributes as private attributes.
WEAK_SECRETS = frozenset(
    {
        "dev-secret-key-change-in-production-must-be-64-chars-minimum",
        "another-secret-key-for-jwt",
        "another-random-secret-key-here",
        "change-this-to-a-random-64-char-string-in-production",
        "changeme",
        "secret",
        "",
    }
)


class Settings(BaseSettings):
    """
    All application settings loaded from environment variables.
    Types are enforced by Pydantic — wrong types raise errors at startup.
    """

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",            # ignore unknown env vars
    )

    # ─────────────────────────────────────────────
    # Application
    # ─────────────────────────────────────────────
    APP_NAME: str = "NeuroCity"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # ─────────────────────────────────────────────
    # Security
    # ─────────────────────────────────────────────
    # ── Signing secrets ──────────────────────────────────────────────
    # These previously had working hardcoded defaults. Because .env.example
    # was corrupt (its first line was a shell heredoc), most deployments never
    # created a .env at all, so they silently signed every JWT with a secret
    # published in this repository. Anyone could forge an admin token.
    #
    # Defaults are now random per process: a missing secret breaks sessions
    # across restarts (loudly, and only in development) instead of quietly
    # accepting forged tokens. In production a real secret is mandatory —
    # see _enforce_production_secrets below.
    SECRET_KEY: str = Field(
        default_factory=lambda: secrets.token_urlsafe(48),
        description="Application signing secret. MUST be set in production.",
    )
    JWT_SECRET_KEY: str = Field(
        default_factory=lambda: secrets.token_urlsafe(48),
        description="JWT signing secret. MUST be set in production.",
    )
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ─────────────────────────────────────────────
    # PostgreSQL
    # ─────────────────────────────────────────────
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "neurocity"
    POSTGRES_USER: str = "neurocity_user"
    POSTGRES_PASSWORD: str = "neurocity_pass"

    @property
    def DATABASE_URL(self) -> str:
        """Async PostgreSQL URL for SQLAlchemy with asyncpg driver."""
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def DATABASE_URL_SYNC(self) -> str:
        """Sync PostgreSQL URL for Alembic migrations (uses psycopg2)."""
        return (
            f"postgresql+psycopg2://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    # ─────────────────────────────────────────────
    # MongoDB
    # ─────────────────────────────────────────────
    MONGO_HOST: str = "localhost"
    MONGO_PORT: int = 27017
    MONGO_DB: str = "neurocity"
    MONGO_USER: Optional[str] = ""
    MONGO_PASSWORD: Optional[str] = ""

    @property
    def MONGO_URL(self) -> str:
        """MongoDB connection URL."""
        # If credentials are empty, return empty string so mongo.py builds no-auth URL
        if not self.MONGO_USER or not self.MONGO_PASSWORD:
            return ""
        return (
            f"mongodb://{self.MONGO_USER}:{self.MONGO_PASSWORD}"
            f"@{self.MONGO_HOST}:{self.MONGO_PORT}/{self.MONGO_DB}"
            f"?authSource=admin"
        )

    # ─────────────────────────────────────────────
    # Redis
    # ─────────────────────────────────────────────
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = "neurocity_redis_pass"
    REDIS_DB: int = 0

    @property
    def REDIS_URL(self) -> str:
        """Redis connection URL."""
        return (
            f"redis://:{self.REDIS_PASSWORD}"
            f"@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        )

    # ─────────────────────────────────────────────
    # Kafka
    # ─────────────────────────────────────────────
    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"
    KAFKA_TOPIC_SENSORS: str = "neurocity.sensors"
    KAFKA_TOPIC_ALERTS: str = "neurocity.alerts"
    KAFKA_TOPIC_PREDICTIONS: str = "neurocity.predictions"

    # ─────────────────────────────────────────────
    # CORS
    # ─────────────────────────────────────────────
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:8000",
        "http://127.0.0.1:3000",
    ]

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        """Allow CORS origins as a JSON string or a list."""
        if isinstance(v, str):
            import json
            try:
                return json.loads(v)
            except Exception:
                return [origin.strip() for origin in v.split(",")]
        return v

    # ─────────────────────────────────────────────
    # MLflow
    # ─────────────────────────────────────────────
    MLFLOW_TRACKING_URI: str = "http://localhost:5000"
    MLFLOW_EXPERIMENT_NAME: str = "neurocity"

    # ─────────────────────────────────────────────
    # External APIs (used in later phases)
    # ─────────────────────────────────────────────
    OPENAI_API_KEY: Optional[str] = None
    PINECONE_API_KEY: Optional[str] = None
    PINECONE_ENVIRONMENT: Optional[str] = None
    PINECONE_INDEX_NAME: str = "neurocity-rag"
    NEXT_PUBLIC_MAPBOX_TOKEN: Optional[str] = None

    # Real-time data providers (all optional — endpoints fall back to
    # realistic simulated Bengaluru data when a key is absent).
    TOMTOM_API_KEY: Optional[str] = None
    OPENWEATHER_API_KEY: Optional[str] = None   # OpenWeatherMap Air Pollution API
    WAQI_TOKEN: Optional[str] = None            # World Air Quality Index token

    # Bengaluru reference coordinates
    BENGALURU_LAT: float = 12.9716
    BENGALURU_LON: float = 77.5946

    # ─────────────────────────────────────────────
    # Exposure controls
    # ─────────────────────────────────────────────
    # Publishing /docs, /redoc and /openapi.json advertises the entire
    # internal API surface. Keep that to non-production environments.
    ENABLE_DOCS: Optional[bool] = None

    @property
    def DOCS_ENABLED(self) -> bool:
        if self.ENABLE_DOCS is not None:
            return self.ENABLE_DOCS
        return self.APP_ENV != "production"

    @property
    def IS_PRODUCTION(self) -> bool:
        return self.APP_ENV.strip().lower() == "production"

    # ─────────────────────────────────────────────
    # Production safety checks
    # ─────────────────────────────────────────────
    @model_validator(mode="after")
    def _enforce_production_secrets(self) -> "Settings":
        """
        Refuse to boot a production instance with a weak or absent secret.

        Failing at startup is the correct behaviour: the alternative is a
        running service that issues forgeable tokens.
        """
        if not self.IS_PRODUCTION:
            return self

        problems: List[str] = []
        for name in ("SECRET_KEY", "JWT_SECRET_KEY"):
            value = getattr(self, name, "") or ""
            if value in WEAK_SECRETS:
                problems.append(f"{name} is a known placeholder value")
            elif len(value) < 32:
                problems.append(f"{name} is shorter than 32 characters")

        if self.DEBUG:
            problems.append("DEBUG must be false in production")

        if any(o.strip() == "*" for o in self.BACKEND_CORS_ORIGINS):
            problems.append(
                "BACKEND_CORS_ORIGINS contains '*', which cannot be combined "
                "with credentialed requests"
            )

        if problems:
            hint = 'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            raise ValueError(
                "Refusing to start in production:\n  - "
                + "\n  - ".join(problems)
                + "\n\nGenerate a secret with: "
                + hint
            )
        return self


# ─────────────────────────────────────────────────────────────
# Singleton instance — import this everywhere
# ─────────────────────────────────────────────────────────────
settings = Settings()


if __name__ == "__main__":
    print("=" * 55)
    print("NeuroCity Backend Settings")
    print("=" * 55)
    print(f"APP_NAME         : {settings.APP_NAME}")
    print(f"APP_ENV          : {settings.APP_ENV}")
    print(f"DEBUG            : {settings.DEBUG}")
    print(f"DATABASE_URL     : {settings.DATABASE_URL}")
    print(f"MONGO_URL        : {settings.MONGO_URL or '(empty - no-auth mode)'}")
    print(f"REDIS_URL        : {settings.REDIS_URL}")
    print(f"JWT_ALGORITHM    : {settings.JWT_ALGORITHM}")
    print(f"KAFKA_SERVERS    : {settings.KAFKA_BOOTSTRAP_SERVERS}")