"""Runtime settings loaded from the environment."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_FILENAME = "harbor-and-pine.md"
SAMPLE_PATH = BACKEND_ROOT / "sample_docs" / SAMPLE_FILENAME
SAMPLE_VECTORS_PATH = BACKEND_ROOT / "sample_docs" / "harbor-and-pine.embeddings.json"


class Settings(BaseSettings):
    """Environment contract for the API process."""

    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    database_url: str = ""
    allowed_origins: str = "http://localhost:3000"
    session_ttl_hours: int = 24
    max_upload_mb: int = 8
    max_chunks_per_file: int = 400
    max_documents_per_session: int = 15
    atrium_testing: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("groq_api_key", "groq_model", "database_url", "allowed_origins", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("session_ttl_hours")
    @classmethod
    def _ttl(cls, value: int) -> int:
        return min(max(value, 1), 24 * 30)

    @field_validator("max_upload_mb")
    @classmethod
    def _upload_cap(cls, value: int) -> int:
        return min(max(value, 1), 20)

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def allowed_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
