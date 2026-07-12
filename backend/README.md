# YouTube Brain Backend

FastAPI service for ingesting YouTube watch events, retrieving transcripts, extracting structured knowledge, indexing chunks with PostgreSQL full-text search and pgvector, and serving retrieval-first chat.

The LLM layer is deliberately downstream of retrieval. Search, ranking, analytics, and recommendations are data-driven.

## Commands

```bash
pip install -e ".[dev,nlp,recommendation]"
alembic upgrade head
uvicorn app.main:app --reload
celery -A app.tasks.celery_app worker --loglevel=INFO
pytest
ruff check app tests
```

## Environment

The backend reads the root `.env` when run from `backend/`, and also supports a backend-local `.env`. Important values:

- `DATABASE_URL`: PostgreSQL URL with pgvector available.
- `REDIS_URL`: Celery broker/result backend.
- `YOUTUBE_BRAIN_API_KEY`: optional bearer token for protected routes. If set, the extension must send the same value from `extension/.env` as `PLASMO_PUBLIC_YOUTUBE_BRAIN_API_KEY`.
- `EMBEDDING_PROVIDER`: defaults to `sentence-transformers`.
- `EMBEDDING_MODEL`: defaults to `BAAI/bge-small-en-v1.5` for sentence-transformers.
- `OPENAI_API_KEY`: enables OpenAI embeddings only when `EMBEDDING_PROVIDER=openai`.
- `GEMINI_API_KEY`: enables answer generation.
- `YOUTUBE_BRAIN_USER_ID`: local single-user identity for extension events.
