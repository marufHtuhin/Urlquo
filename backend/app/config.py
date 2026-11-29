"""Urlquo configuration.

Reads environment variables (optionally from a .env file in development).
Production fail-fast for SECRET_KEY is enforced in app/main.py at startup.
"""
from __future__ import annotations

import os
from urllib.parse import urlparse

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    DATABASE_URL: str = "sqlite:///./urlquo.db"
    SECRET_KEY: str = DEV_SECRET
    APP_ENV: str = "development"
    SHORT_BASE_URL: str = "http://localhost:8000"
    ALLOWED_ORIGINS: str = "http://localhost:5173"
    # When true (env URLQUO_TESTING=1 or TESTING=1) the rate limiter is
    # disabled and the admin bootstrap is skipped, so importing the app
    # under pytest is safe. Set before any app.* import (see tests/conftest.py).
    TESTING: bool = Field(
        default=False,
        validation_alias=AliasChoices("URLQUO_TESTING", "TESTING"),
    )
    # Brevo (password-reset emails): API key + sender address. EMAIL_FROM
    # must be a sender address verified in the Brevo account (no domain
    # needed — a verified Gmail address works). When either is unset,
    # forgot-password still returns its generic 200 and the reset email
    # is simply not sent (a warning is logged).
    BREVO_API_KEY: str | None = None
    EMAIL_FROM: str | None = None
    # Optional admin bootstrap: when BOTH are set, startup creates this
    # user (if missing) and promotes them to admin. Never set in tests
    # (bootstrap is skipped when TESTING).
    ADMIN_EMAIL: str | None = None
    ADMIN_PASSWORD: str | None = None

    @field_validator("BREVO_API_KEY", mode="before")
    @classmethod
    def _strip_pasted_secret(cls, value: object) -> object:
        """Strip copy-paste whitespace from a pasted API key.

        A trailing newline or space pasted into a Render env var makes
        the key invalid at the provider while `configured` checks still
        report true — a confusing failure. Stripping here removes that
        whole class of bug."""
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value

    @property
    def normalized_database_url(self) -> str:
        """Rewrite mysql:// to mysql+pymysql://; leave sqlite/other URLs alone."""
        url = self.DATABASE_URL
        if url.startswith("mysql://"):
            url = "mysql+pymysql://" + url[len("mysql://"):]
        return url

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() == "production"

    def engine_connect_args(self) -> dict:
        """TiDB Cloud TLS: pass the certifi CA bundle when the host is TiDB.

        Mirrors the standard PulseWatch pattern (ssl dict for PyMySQL).
        """
        try:
            host = urlparse(self.normalized_database_url).hostname or ""
        except Exception:
            host = ""
        if host.endswith(".tidbcloud.com"):
            import certifi

            return {"ssl": {"ca": certifi.where()}}
        return {}


settings = Settings()


def validate_secret_key(s: Settings = settings) -> None:
    """Fail fast in production when SECRET_KEY is missing or still the dev default."""
    if s.is_production and (not s.SECRET_KEY or s.SECRET_KEY == DEV_SECRET):
        raise RuntimeError(
            "SECRET_KEY must be set to a strong random value when APP_ENV=production "
            "(it is missing or still the dev default)."
        )
