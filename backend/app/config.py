"""Application configuration. All secrets come from the environment."""
from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent
RULES_DIR = BASE_DIR / "rules"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "TaxPilot AI"
    env: str = "development"  # development | production
    debug: bool = False

    # --- database -------------------------------------------------------
    # Postgres in production/docker; SQLite is the sandbox/offline fallback.
    database_url: str = "sqlite:///./taxpilot.db"

    # --- auth -----------------------------------------------------------
    secret_key: str = ""
    access_token_minutes: int = 30
    refresh_token_days: int = 14
    jwt_algorithm: str = "HS256"
    # Fernet key for encrypting sensitive columns (GSTIN, PAN, bank refs).
    field_encryption_key: str = ""

    # --- AI -------------------------------------------------------------
    # Server-side only. When unset the chat returns an explicit
    # "not configured" state instead of failing or faking an answer.
    gemini_api_key: str = ""
    ai_model: str = "gemini-2.0-flash"
    ai_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    ai_max_output_tokens: int = 1200
    ai_timeout_seconds: float = 45.0

    # --- email (contact form) -------------------------------------------
    contact_notify_email: str = ""

    # --- billing ---------------------------------------------------------
    # "off" -> UI shows a labelled "payments not connected" state.
    # "test" -> Stripe TEST-mode checkout, clearly badged TEST.
    stripe_mode: str = "off"
    stripe_secret_key: str = ""
    stripe_price_id: str = ""

    # --- limits ----------------------------------------------------------
    rate_limit_auth_per_minute: int = 10
    rate_limit_ai_per_minute: int = 20
    max_upload_mb: int = 12

    # --- urls -------------------------------------------------------------
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def ai_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def billing_state(self) -> str:
        """off | test | live_unconfigured"""
        if self.stripe_mode == "test" and self.stripe_secret_key.strip():
            return "test"
        return "off"


# Fixed development seed. NOT a secret and NOT used in production: it exists so
# that two dev processes (the seed script and the API) can decrypt the same rows.
DEV_FIELD_KEY_SEED = "taxpilot-development-only-field-key"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    # Dev fallback so `uvicorn app.main:app` works out of the box; production
    # refuses to boot with a generated key (see app.main lifespan check).
    if not s.secret_key:
        s.secret_key = "dev-insecure-" + secrets.token_hex(8)
    if not s.field_encryption_key:
        from base64 import urlsafe_b64encode
        import hashlib

        digest = hashlib.sha256(DEV_FIELD_KEY_SEED.encode()).digest()
        s.field_encryption_key = urlsafe_b64encode(digest).decode()
    return s


settings = get_settings()
