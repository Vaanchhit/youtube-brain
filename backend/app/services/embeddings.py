from __future__ import annotations

import hashlib
import logging
import math
from abc import ABC, abstractmethod
from functools import lru_cache

from openai import OpenAI

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmbeddingProvider(ABC):
    model: str
    dimensions: int

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError


class OpenAIEmbeddingProvider(EmbeddingProvider):
    def __init__(self, *, api_key: str | None = None, model: str | None = None, dimensions: int | None = None):
        self.model = model or settings.openai_embedding_model
        self.dimensions = dimensions or settings.openai_embedding_dimensions
        self._client = OpenAI(api_key=api_key or settings.openai_api_key)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        response = self._client.embeddings.create(
            model=self.model,
            input=texts,
            dimensions=self.dimensions,
        )
        return [item.embedding for item in response.data]


class SentenceTransformersEmbeddingProvider(EmbeddingProvider):
    def __init__(
        self,
        *,
        model: str | None = None,
        dimensions: int | None = None,
    ):
        from sentence_transformers import SentenceTransformer

        self.model = model or settings.sentence_transformers_model
        self.dimensions = dimensions or settings.openai_embedding_dimensions
        self._model = SentenceTransformer(self.model)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors = self._model.encode(texts, normalize_embeddings=True)
        return [_fit_dimensions(vector.tolist()) for vector in vectors]


class HashEmbeddingProvider(EmbeddingProvider):
    """Deterministic local provider for tests and development without network calls."""

    def __init__(self, *, dimensions: int = 384, model: str = "hash-embedding-dev"):
        self.dimensions = dimensions
        self.model = model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [hash_embedding(text, dimensions=self.dimensions) for text in texts]


@lru_cache(maxsize=1)
def get_embedding_provider() -> EmbeddingProvider:
    provider = settings.embedding_provider.lower().strip()
    if provider == "openai" or (provider == "auto" and settings.openai_api_key):
        return OpenAIEmbeddingProvider()
    if provider in {"sentence-transformers", "sentence_transformers", "local", "auto"}:
        try:
            return SentenceTransformersEmbeddingProvider()
        except Exception:  # pragma: no cover - optional local model availability
            logger.warning("Sentence Transformers unavailable; using deterministic hash embeddings")
            return HashEmbeddingProvider(dimensions=settings.openai_embedding_dimensions)
    if provider == "hash":
        return HashEmbeddingProvider(dimensions=settings.openai_embedding_dimensions)
    raise ValueError(f"Unknown embedding provider: {settings.embedding_provider}")


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def hash_embedding(text: str, *, dimensions: int) -> list[float]:
    values: list[float] = []
    seed = content_hash(text)
    counter = 0
    while len(values) < dimensions:
        digest = hashlib.sha256(f"{seed}:{counter}".encode()).digest()
        for byte in digest:
            values.append((byte / 255.0) * 2 - 1)
            if len(values) == dimensions:
                break
        counter += 1
    norm = math.sqrt(sum(value * value for value in values)) or 1.0
    return [value / norm for value in values]


def embed_chunks(provider: EmbeddingProvider, chunk_texts: list[str]) -> list[tuple[str, list[float]]]:
    return [(content_hash(text), vector) for text, vector in zip(chunk_texts, provider.embed_texts(chunk_texts), strict=True)]


def _fit_dimensions(values: list[float]) -> list[float]:
    if len(values) == settings.openai_embedding_dimensions:
        return values
    if len(values) > settings.openai_embedding_dimensions:
        trimmed = values[: settings.openai_embedding_dimensions]
        norm = math.sqrt(sum(value * value for value in trimmed)) or 1.0
        return [value / norm for value in trimmed]
    return values + [0.0] * (settings.openai_embedding_dimensions - len(values))
