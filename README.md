# YouTube Brain

YouTube Brain is a retrieval-first Chrome extension and FastAPI backend for turning a user's YouTube watch history into a semantic memory system.

It is intentionally not an AI summarizer. The LLM only sees evidence retrieved from the user's own watched videos and is used for final response synthesis.

## Architecture

- `extension/`: Plasmo, React, TypeScript, Tailwind sidebar injected into YouTube.
- `backend/`: FastAPI ingestion, retrieval, chat, analytics, and recommendation APIs.
- `postgres + pgvector`: normalized watch history, transcripts, metadata, full-text search, vector search.
- `redis + celery`: asynchronous transcript ingestion and indexing.
- `sentence-transformers`: local chunk embeddings using `BAAI/bge-small-en-v1.5` by default. OpenAI embeddings are optional when explicitly configured.
- `Gemini Flash`: answer generation only, after retrieval.

## Core Pipeline

1. The extension detects watched YouTube videos and sends incremental watch events.
2. The backend upserts channels, videos, and watch sessions immediately.
3. Celery fetches transcripts, cleans captions, normalizes timestamps, and chunks by sentence boundaries.
4. Metadata extraction stores entities, topics, keywords, URLs, books, frameworks, technologies, products, languages, financial metrics, currencies, dates, locations, and statistics in relational tables.
5. Chunk embeddings are generated and stored in pgvector. Entire transcripts are never embedded.
6. Retrieval combines PostgreSQL full-text search, vector similarity, metadata filters, and configurable ranking weights.
7. Chat answers are generated only from timestamped retrieved evidence.

## Local Setup

```bash
cp .env.example .env
cp extension/.env.example extension/.env
npm install
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,nlp,recommendation]"
```

Start infrastructure and services:

```bash
docker compose up postgres redis
cd backend
alembic upgrade head
uvicorn app.main:app --reload
celery -A app.tasks.celery_app worker --loglevel=INFO
```

Start the extension:

```bash
npm run dev:extension
```

Then load the Plasmo development extension in Chrome and open YouTube.

## Validation

```bash
npm run build:extension
npm --workspace extension run typecheck
npm --workspace extension run test
cd backend
pytest
ruff check app tests
```

## Retrieval Contract

The chatbot must not answer from model memory. The backend follows this flow:

`question -> intent detection -> hybrid retrieval -> ranking -> context assembly -> LLM -> response`

Every evidence item includes the transcript chunk, video ID, timestamp range, score components, and a YouTube timestamp URL.

Intent detection is handled by a shared classifier stack in `backend/app/services/intent_classifier.py`. It classifies statistics, recommendations, synthesis, search, and hybrid questions, extracts the retrieval subject, and carries time filters into retrieval/query planning.

## Recommendation Contract

Recommendations are data-driven:

- Similar watched videos: topic, entity, keyword, creator, and embedding similarity.
- New videos to watch: currently ranks any catalog videos not yet watched by the user. External YouTube discovery candidates can be added later without changing the retrieval core.
- Collaborative filtering is intentionally isolated as a future model layer, not required for the first local single-user build.
# youtube-brain
