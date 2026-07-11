"""
Central runtime configuration — every tunable lives here, loaded from .env.

Import `settings` (a cached singleton). Nothing else in api/ should read
os.environ directly, except ai_tools.py which must stay stdlib-only.
"""

import os
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=os.path.join(BASE_DIR, ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Database ────────────────────────────────────────────────────────────
    # Postgres is the only supported database (docker compose up -d postgres).
    # SQLite remains solely for the test suite, which overrides this via env.
    database_url: str = "postgresql+psycopg://erp:erp@localhost:5432/erp"

    # ── API server ──────────────────────────────────────────────────────────
    api_host: str = "127.0.0.1"
    api_port: int = 5005
    cors_origins: List[str] = ["http://localhost:3001"]

    # ── Auth ────────────────────────────────────────────────────────────────
    # JWT_SECRET is mandatory for any non-dev deployment; the dev fallback is
    # deliberately invalid for production (checked in auth.py).
    jwt_secret: str = "dev-only-insecure-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expiry_hours: int = 12

    # ── PII encryption (AES-256-GCM key + HMAC blind-index key) ─────────────
    # Generate with:  python -c "import secrets,base64; print(base64.b64encode(secrets.token_bytes(32)).decode())"
    pii_enc_key: str = ""  # base64-encoded 32 bytes; empty = PII writes rejected
    pii_index_key: str = ""  # base64-encoded 32 bytes for blind-index HMAC

    # ── MCP server ──────────────────────────────────────────────────────────
    mcp_host: str = "127.0.0.1"
    mcp_port: int = 5006
    mcp_auth_token: str = ""  # empty = no bearer check (only safe on localhost)

    # ── Document vault (MinIO / any S3-compatible store) ────────────────────
    s3_endpoint: str = "http://localhost:9000"
    s3_access_key: str = "erp-minio"
    s3_secret_key: str = "erp-minio-secret"
    s3_bucket: str = "erp-documents"
    s3_presign_expiry_seconds: int = 300
    max_upload_mb: int = 10

    # ── Upload virus scanning (ClamAV via docker-compose; off by default) ────
    clamav_enabled: bool = False
    clamav_host: str = "127.0.0.1"
    clamav_port: int = 3310

    # ── LLM (Gemini) ────────────────────────────────────────────────────────
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-pro"
    gemini_fallback_model: str = "gemini-2.5-flash"

    # ── Internal service base for AI tool pass-through calls ────────────────
    erp_api_base: str = "http://localhost:5005/api"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
