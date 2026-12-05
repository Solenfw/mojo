"""
All configuration comes from environment variables. Locally, the Makefile supplies them from the
secrets file with `uv run --env-file`; elsewhere, set them in the process environment.
"""

import os
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# MOJO_ENV_FILE replaces the secrets file; the tests point it at an empty file so they never read it.
ENV_PATH = Path(os.environ.get("MOJO_ENV_FILE") or Path.home() / ".config" / "secrets" / "mojo" / ".env")


class Settings(BaseSettings):
    # extra="ignore": the secrets file also holds POSTGRES_* values meant for docker compose
    model_config = SettingsConfigDict(env_file=ENV_PATH, env_file_encoding="utf-8", extra="ignore")
    secret_key: str = Field(min_length=32)  # signs access tokens; generate with `openssl rand -hex 32`
    algorithm: str = "HS256"
    database_url: str
    database_echo: bool = False  # log every SQL statement (local debugging only)
    frontend_origins: list[str] = ["http://localhost:3000"]  # JSON list, e.g. ["https://app.example.com"]

    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30
    refresh_cookie_secure: bool = False  # set true anywhere served over HTTPS
    refresh_cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # "Sign in with Google": the OAuth Client ID (…apps.googleusercontent.com) that ID tokens must be issued for.
    # Not a secret; the client gets the same value as NEXT_PUBLIC_GOOGLE_CLIENT_ID. Unset: Google sign-in is off.
    google_client_id: str | None = None

    gemini_api_key: str | None = None  # unset: the writing review gives its basic checks only
    # Guided-writing review, through the Interactions API: tried in order, falling back when one is overloaded
    # or slow. Flash-lite answers in about 5 s; gemini-4-hydrogen is often "high demand" (503) for now.
    # A JSON list; in an env file, quote it whole: GEMINI_TEXT_MODELS='["a","b"]'.
    gemini_text_models: list[str] = ["gemini-3.5-flash-lite", "gemini-4-hydrogen"]
    # Google refuses Gemini requests from some hosting regions ("User location is not supported"); the deployed
    # API runs in one. There, GEMINI_BASE_URL points at the client's forwarder on Vercel (https://<site>/gemini),
    # which calls Google from the US and only accepts requests carrying GEMINI_PROXY_SECRET. Unset: call Google.
    gemini_base_url: str | None = None
    gemini_proxy_secret: str | None = None

    # Where listening media is served from: the R2 bucket's public address (https://pub-….r2.dev). Content
    # stores paths inside it (listening/x.mp3); empty serves them from the site root (client/public).
    media_base_url: str = ""

    # The R2 bucket behind MEDIA_BASE_URL, for files learners upload (avatars). Unset: uploads answer 503.
    r2_account_id: str | None = None
    r2_access_key_id: str | None = None
    r2_secret_access_key: str | None = None
    r2_bucket: str | None = None


settings = Settings()
