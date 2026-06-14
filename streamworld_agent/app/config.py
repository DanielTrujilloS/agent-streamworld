"""
config.py — Variables de entorno centralizadas.

Usa pydantic-settings para validar y tipar cada variable.
Carga automáticamente desde .env en la raíz del proyecto.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


_BASE_DIR = Path(__file__).resolve().parent.parent  # streamworld_agent/


class Settings(BaseSettings):
    """Configuración global de la aplicación."""

    model_config = SettingsConfigDict(
        env_file=str(_BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── LLM ──────────────────────────────────────────
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # ── WhatsApp Cloud API ───────────────────────────
    wa_phone_number_id: str = ""
    wa_access_token: str = ""
    wa_verify_token: str = "mi_token_secreto"

    # ── Base de datos ────────────────────────────────
    database_url: str = f"sqlite+aiosqlite:///{_BASE_DIR / 'streamworld.db'}"

    # ── Opcional ─────────────────────────────────────
    log_level: str = "INFO"
    knowledge_dir: str = str(_BASE_DIR / "knowledge")


@lru_cache
def get_settings() -> Settings:
    """Singleton cacheado de la configuración."""
    return Settings()
