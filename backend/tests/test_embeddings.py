import math

from app.core.config import Settings
from app.services.embeddings import HashEmbeddingProvider, content_hash, embed_chunks


def test_hash_embedding_provider_is_deterministic_and_normalized():
    provider = HashEmbeddingProvider(dimensions=16)
    first = provider.embed_texts(["network effects"])[0]
    second = provider.embed_texts(["network effects"])[0]

    assert first == second
    assert len(first) == 16
    assert math.isclose(sum(value * value for value in first), 1.0, rel_tol=1e-9)


def test_embed_chunks_returns_content_hashes_with_vectors():
    provider = HashEmbeddingProvider(dimensions=8)
    embedded = embed_chunks(provider, ["a", "b"])

    assert embedded[0][0] == content_hash("a")
    assert len(embedded[1][1]) == 8


def test_settings_default_sentence_transformer_is_bge_small(monkeypatch):
    monkeypatch.delenv("SENTENCE_TRANSFORMERS_MODEL", raising=False)
    monkeypatch.delenv("EMBEDDING_MODEL", raising=False)

    settings = Settings(_env_file=None)

    assert settings.sentence_transformers_model == "BAAI/bge-small-en-v1.5"


def test_settings_accepts_embedding_model_alias():
    settings = Settings(_env_file=None, EMBEDDING_MODEL="BAAI/bge-small-en-v1.5")

    assert settings.sentence_transformers_model == "BAAI/bge-small-en-v1.5"
