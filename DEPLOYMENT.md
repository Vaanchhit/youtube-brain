# Cloud Deployment Guide

This guide walks through deploying YouTube Brain to Railway with Supabase and Upstash.

## Architecture Overview

- **Backend**: FastAPI + Celery workers on Railway
- **Database**: PostgreSQL with pgvector on Supabase
- **Cache**: Redis on Upstash
- **Frontend**: Chrome extension pointing to Railway backend URL
- **Source**: GitHub (for Railway autodeploy)

## Prerequisites

1. [Railway account](https://railway.app)
2. [Supabase account](https://supabase.com)
3. [Upstash account](https://upstash.com)
4. GitHub repository with the codebase
5. API keys for embeddings/LLM (OpenAI for embeddings, Gemini for generation)

## Step 1: Create Supabase Project

1. Log in to [Supabase Console](https://supabase.com/dashboard)
2. Click **New Project**
3. Select your organization
4. **Name**: `youtube-brain`
5. **Password**: Generate a strong password (save it)
6. **Region**: Choose closest to your users
7. **Pricing Plan**: Choose based on your needs
8. Click **Create new project**
9. Wait for initialization (5–10 minutes)

## Step 2: Enable pgvector in Supabase

1. In Supabase console, go to **SQL Editor**
2. Click **New Query**
3. Run this command:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
4. Click **Execute**

## Step 3: Get Supabase Connection String

1. In Supabase console, go to **Project Settings** → **Database**
2. Under **Connection String**, copy the **Connection pooling** (Pgbouncer) string
3. Format: `postgresql+psycopg://[user]:[password]@[host]:[port]/[database]`
4. Replace `[password]` with your project password
5. Ensure the format includes `+psycopg` for async support

**Example**:
```
postgresql+psycopg://postgres:your_password@db.xxxxx.supabase.co:6543/postgres
```

## Step 4: Create Upstash Redis Database

1. Log in to [Upstash Console](https://console.upstash.com)
2. Click **Create Database**
3. **Name**: `youtube-brain-redis`
4. **Region**: Choose closest to Railway region
5. **Type**: Redis
6. Click **Create**
7. Wait for creation

## Step 5: Get Upstash Redis Connection String

1. In Upstash console, select your database
2. Copy the **Redis CLI** connection string
3. Format: `redis://:[password]@[host]:[port]`

**Example**:
```
redis://:xxxxxxxxxxxxx@us1-clean-penguin-xxxxx.upstash.io:33456
```

## Step 6: Create Railway Project and Connect GitHub

1. Log in to [Railway Dashboard](https://railway.app/dashboard)
2. Click **New Project**
3. Select **Deploy from GitHub repo**
4. Authorize GitHub if needed
5. Select your `youtube-brain` repository
6. Click **Deploy**

Railway will detect the `Dockerfile` and `Procfile` and start building.

## Step 7: Configure Environment Variables in Railway

1. In Railway project dashboard, click **Variables**
2. Add the following variables:

```
DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@db.xxxxx.supabase.co:6543/postgres
REDIS_URL=redis://:PASSWORD@us1-clean-penguin-xxxxx.upstash.io:33456
BACKEND_CORS_ORIGINS=https://YOUR_RAILWAY_APP.up.railway.app,chrome-extension://*
YOUTUBE_BRAIN_API_KEY=your_optional_api_key
YOUTUBE_BRAIN_USER_ID=00000000-0000-0000-0000-000000000001
EMBEDDING_PROVIDER=sentence-transformers
EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
OPENAI_API_KEY=sk-xxxxx (if using OpenAI embeddings)
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-2.0-flash
```

3. Click **Save**

## Step 8: Create Separate Celery Worker Service

The Procfile defines both the API and worker processes. Railway will run both.

1. In Railway project, go to **Services**
2. Verify two services exist:
   - `api` (FastAPI)
   - `worker` (Celery)

If only one appears:
1. Click **+ New Service**
2. Select **Public Repo**
3. Point to your repository
4. In **Service Settings**, set start command: `cd backend && celery -A app.tasks.celery_app worker --loglevel=INFO`
5. Set environment variables (same as API service)
6. Click **Deploy**

## Step 9: Run Database Migrations

The API service runs migrations on startup (see `Procfile`):
```
api: cd backend && alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

1. After API service deploys, check logs to confirm migrations ran
2. In Railway dashboard, click the **api** service
3. Go to **Deployments**
4. Click the latest deployment
5. Check logs for:
   ```
   INFO  [alembic.runtime.migration] Context impl PostgresqlImpl
   INFO  [alembic.runtime.migration] Will assume transactional DDL is supported by the backend
   ```

## Step 10: Verify API is Running

1. Get the Railway app URL from the API service dashboard
2. Curl the health endpoint:
   ```bash
   curl https://YOUR_RAILWAY_APP.up.railway.app/health
   ```
3. Should return: `{"status": "ok"}`

## Step 11: Update Frontend Environment

1. In your local environment, update `extension/.env`:
   ```
   PLASMO_PUBLIC_YOUTUBE_BRAIN_API_BASE_URL=https://YOUR_RAILWAY_APP.up.railway.app
   PLASMO_PUBLIC_YOUTUBE_BRAIN_API_KEY=your_optional_api_key
   ```

2. Rebuild the extension:
   ```bash
   npm run build:extension
   ```

3. Load the extension in Chrome and test on YouTube

## Step 12: Verify End-to-End Integration

### Test Watch Event Ingestion

1. Open YouTube and play a video
2. The extension should show the sidebar
3. Watch a few seconds
4. Check Railway API logs for watch event received

### Test Retrieval

1. Watch multiple videos to build some history
2. In the extension, search for content from watched videos
3. Should return results with timestamps
4. Click a result to seek to that point on YouTube

### Test Chat

1. Ask a question about watched content
2. Should retrieve relevant evidence and generate a response

### Test Recommendations

1. Click the Recommendations tab
2. Should show similar videos based on watched history

## Troubleshooting

### Database Connection Errors

**Error**: `psycopg.OperationalError: FATAL: sorry, too many connections`

**Solution**: Use Supabase Pgbouncer connection string (copy from **Connection Pooling** tab, not Session).

### Redis Connection Errors

**Error**: `ConnectionError: Error -2 connecting to redis`

**Solution**: Verify Upstash Redis URL format and network connectivity. Check Railway logs for exact error.

### Extension Cannot Reach Backend

**Error**: `CORS error` or `Failed to fetch`

**Solution**:
1. Verify `BACKEND_CORS_ORIGINS` includes the Railway app URL
2. Restart API service
3. Verify extension `.env` has correct backend URL
4. Rebuild extension

### Migrations Not Running

**Error**: Tables don't exist when API starts

**Solution**: Check that the Procfile correctly runs migrations before starting the API.

## Production Checklist

- [ ] Supabase pgvector enabled
- [ ] All environment variables set in Railway
- [ ] API migrations running successfully
- [ ] Worker service deployed separately
- [ ] Extension `.env` points to production Railway URL
- [ ] Health check endpoint responding
- [ ] Watch event ingestion working
- [ ] Retrieval returning results
- [ ] Chat generating responses
- [ ] Recommendations appearing

## Monitoring

### Railway Logs

Click **api** service → **Deployments** → Latest → **Logs** to view real-time logs.

### Upstash Redis Monitoring

In Upstash console, select your database to view statistics and monitor connections.

### Supabase Monitoring

In Supabase console, go to **Monitoring** to view database metrics, connection count, and query performance.

## Scaling

As usage grows:

1. **Database**: Upgrade Supabase plan for higher connection limits
2. **Redis**: Upgrade Upstash plan for higher memory
3. **Workers**: Deploy additional Celery workers by creating new Railway services
4. **API**: Railway automatically scales based on resource usage

## Cost Estimation

Monthly costs (rough):

- **Railway**: $5 (always-on) + usage
- **Supabase**: $25 (Pro tier) for reasonable usage
- **Upstash**: $5 (Free tier up to 10,000 commands/day)
- **Embedding/LLM APIs**: Variable (Gemini free tier, OpenAI paid)

## Rollback

If issues occur after deployment:

1. Go to Railway dashboard
2. Click the **api** service
3. Go to **Deployments**
4. Click an earlier deployment
5. Click **Redeploy**

## Next Steps

- Set up error monitoring (Sentry integration available in Railway)
- Configure backup schedules in Supabase
- Set up automated database scaling policies
- Create GitHub actions for CI/CD if not using Railway's native integration
