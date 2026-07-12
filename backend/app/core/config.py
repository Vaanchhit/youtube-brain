from __future__ import annotations

from functools import lru_cache
from typing import Any

from pydantic import AliasChoices, Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    api_key: str | None = Field(default=None, alias="YOUTUBE_BRAIN_API_KEY")
    database_url: str = Field(
        default="postgresql+psycopg://youtube_brain:youtube_brain@localhost:5432/youtube_brain",
        alias="DATABASE_URL",
    )
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        alias="REDIS_URL",
    )
    embedding_provider: str = "sentence-transformers"
    openai_api_key: str | None = None
    openai_embedding_model: str = "text-embedding-3-small"
    openai_embedding_dimensions: int = 1536
    sentence_transformers_model: str = Field(
        default="BAAI/bge-small-en-v1.5",
        validation_alias=AliasChoices("SENTENCE_TRANSFORMERS_MODEL", "EMBEDDING_MODEL"),
    )
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.0-flash"
    backend_cors_origins: str = Field(
        default="http://localhost:1947,chrome-extension://*",
        alias="BACKEND_CORS_ORIGINS",
    )
    default_user_id: str = Field(
        default="00000000-0000-0000-0000-000000000001",
        alias="YOUTUBE_BRAIN_USER_ID",
    )
    chunk_target_tokens: int = 600
    chunk_overlap_tokens: int = 80
    transcript_fetch_timeout_seconds: int = 8

    semantic_weight: float = 0.42
    lexical_weight: float = 0.24
    keyword_weight: float = 0.1
    completion_weight: float = 0.07
    rewatch_weight: float = 0.05
    recency_weight: float = 0.05
    creator_affinity_weight: float = 0.04
    like_weight: float = 0.03

    @computed_field
    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.backend_cors_origins.split(",") if origin.strip()]

    @computed_field
    @property
    def ranking_weights(self) -> dict[str, float]:
        return {
            "semantic": self.semantic_weight,
            "lexical": self.lexical_weight,
            "keyword": self.keyword_weight,
            "completion": self.completion_weight,
            "rewatch": self.rewatch_weight,
            "recency": self.recency_weight,
            "creator_affinity": self.creator_affinity_weight,
            "like": self.like_weight,
        }

    def as_public_dict(self) -> dict[str, Any]:
        values = self.model_dump()
        for key in ("api_key", "openai_api_key", "gemini_api_key"):
            values.pop(key, None)
        return values


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
