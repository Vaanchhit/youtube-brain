# Post-Deployment Validation Checklist

Use this checklist after deploying to Railway to verify all systems are working correctly.

## 1. Backend Service Health

- [ ] Railway API service is running (green status)
- [ ] API logs show no errors on startup
- [ ] Health check endpoint responds: `curl https://your-app.up.railway.app/health`
- [ ] Response is: `{"status": "ok"}`

## 2. Database Connection

- [ ] Supabase pgvector extension is enabled
- [ ] Alembic migrations ran successfully on startup
- [ ] API logs show: `INFO  [alembic.runtime.migration]` messages
- [ ] No connection pool exhaustion errors in logs
- [ ] Tables exist: `channels`, `videos`, `watch_sessions`, `transcript_chunks`, `embeddings`

## 3. Redis Connection

- [ ] Celery worker service is running
- [ ] Worker logs show: `Connected to redis://...`
- [ ] No Redis connection timeout errors
- [ ] Worker is ready to process tasks

## 4. API Endpoints

Test each endpoint with curl or Postman:

```bash
# Health check
curl https://your-app.up.railway.app/health

# Watch events (requires valid watch event payload)
curl -X POST https://your-app.up.railway.app/api/v1/watch-events \
  -H "Content-Type: application/json" \
  -d '{
    "youtube_video_id": "test123",
    "title": "Test Video",
    "url": "https://www.youtube.com/watch?v=test123",
    "channel": {"name": "Test Channel"},
    "started_at": "2026-07-12T00:00:00Z",
    "last_position_seconds": 60,
    "duration_watched_seconds": 60,
    "completion_ratio": 0.5,
    "rewatch_count": 0
  }'

# Timeline (should work even with no data)
curl https://your-app.up.railway.app/api/v1/timeline

# Statistics
curl https://your-app.up.railway.app/api/v1/statistics

# Topics
curl https://your-app.up.railway.app/api/v1/topics

# Recommendations
curl https://your-app.up.railway.app/api/v1/recommendations
```

- [ ] `/health` returns 200 with `{"status": "ok"}`
- [ ] `/api/v1/watch-events` returns 200 with `{"video_id": "...", "queued": true}`
- [ ] `/api/v1/timeline` returns 200 with empty or populated list
- [ ] `/api/v1/statistics` returns 200 with stats object
- [ ] `/api/v1/topics` returns 200 with topics list
- [ ] `/api/v1/recommendations` returns 200 with recommendations list

## 5. CORS Configuration

- [ ] Backend CORS origins include: `https://your-app.up.railway.app` and `chrome-extension://*`
- [ ] Test CORS by making a cross-origin request from the extension

## 6. Extension Setup

- [ ] Update `extension/.env`: `PLASMO_PUBLIC_YOUTUBE_BRAIN_API_BASE_URL=https://your-app.up.railway.app`
- [ ] Update `extension/package.json` manifest if needed to include Railway URL in `host_permissions`
- [ ] Rebuild extension: `npm run build:extension`
- [ ] Load extension in Chrome from `extension/build/chrome-mv3-prod`

## 7. End-to-End Integration

### Watch Event Ingestion

- [ ] Open YouTube and play a video with extension loaded
- [ ] Extension sidebar appears
- [ ] Watch 5+ seconds of a video
- [ ] Sync indicator shows "syncing" → "synced"
- [ ] No errors in extension console (Chrome DevTools → Extensions)
- [ ] Railway API logs show: `POST /api/v1/watch-events` with 200 status
- [ ] Check Supabase: `watch_sessions` table has records

### Transcript Processing

- [ ] Celery worker processes the ingestion task
- [ ] Check worker logs for: `Fetching transcript for video_id=...`
- [ ] Wait 30-60 seconds for transcript fetch and chunking
- [ ] Supabase: `transcript_chunks` table has records
- [ ] Supabase: `embeddings` table has vectors

### Search & Retrieval

- [ ] Watch multiple videos (at least 2) to build history
- [ ] In extension sidebar, type in search box: "topic from watched video"
- [ ] Click search or wait for auto-search
- [ ] Results appear with timestamps and evidence
- [ ] Click a result → seeks to timestamp on YouTube
- [ ] No CORS errors in browser console

### Chat & Answer Generation

- [ ] Type question in extension sidebar: "What did I watch about [topic]?"
- [ ] Chat sends request to backend
- [ ] Backend retrieves relevant chunks
- [ ] If `GEMINI_API_KEY` is set: Gemini generates answer
- [ ] If not set: Backend returns default message with evidence count
- [ ] Evidence shows video titles, timestamps, thumbnails
- [ ] Follow-up questions appear (if configured)
- [ ] No errors in browser console

### Recommendations

- [ ] Click "Recommendations" tab in sidebar (if UI has it)
- [ ] Recommendations appear based on watched history
- [ ] Each recommendation shows title, thumbnail, score

## 8. Error Handling

- [ ] Try invalid API key (if auth is enabled) → 403 response
- [ ] Try with no data → endpoints return empty or default responses
- [ ] Try malformed JSON → 422 validation error
- [ ] Turn off internet → clear error message in extension

## 9. Logging & Monitoring

### Railway Logs
- [ ] Check API service logs for any errors
- [ ] Check worker service logs for task processing
- [ ] No repeated connection errors

### Supabase Monitoring
- [ ] Check database connections count
- [ ] Verify query performance (no slow queries)
- [ ] Check storage usage

### Upstash Monitoring
- [ ] Check Redis commands/day usage
- [ ] Verify no high connection count

## 10. Performance

- [ ] API response time on `/health`: < 100ms
- [ ] Watch event ingestion: < 1s
- [ ] Search query: < 2s
- [ ] Chat response (with Gemini): < 10s
- [ ] Celery worker processes tasks within 2 minutes

## 11. Data Integrity

- [ ] Database backup configured in Supabase (recommended)
- [ ] Can retrieve same data after API restart
- [ ] CORS errors do not prevent data ingestion

## 12. Troubleshooting

If any check fails:

### API won't start
- [ ] Check `DATABASE_URL` format (must use pgbouncer for connection pooling)
- [ ] Check `REDIS_URL` format
- [ ] Check all required environment variables are set
- [ ] Check Dockerfile builds without errors: `docker build backend -t test`

### Can't connect to database
- [ ] Verify Supabase database is running
- [ ] Test connection with psql: `psql postgresql://...`
- [ ] Check network firewall (Railway should have automatic network rules)

### Can't connect to Redis
- [ ] Verify Upstash Redis is running
- [ ] Test connection with redis-cli
- [ ] Check URL format: `redis://:[password]@[host]:[port]`

### Extension can't reach backend
- [ ] Check `PLASMO_PUBLIC_YOUTUBE_BRAIN_API_BASE_URL` is set
- [ ] Check extension `manifest.json` includes Railway URL in `host_permissions`
- [ ] Check CORS origins in backend config
- [ ] Rebuild extension after changing env

### Transcripts not processing
- [ ] Check Celery worker is running
- [ ] Check `REDIS_URL` on worker service
- [ ] Check YouTube Transcript API rate limits
- [ ] Check worker logs: `celery -A app.tasks.celery_app worker --loglevel=DEBUG`

### Gemini not generating answers
- [ ] Check `GEMINI_API_KEY` is set correctly
- [ ] Check Gemini API is enabled in Google Cloud Console
- [ ] Check API quota limits
- [ ] Verify request format in backend: `app/services/llm.py`

## Next Steps

1. Create automated backups for Supabase
2. Set up error monitoring (Sentry integration in Railway)
3. Configure auto-scaling for load balancing (if needed)
4. Document custom domain setup (if using Railway custom domains)
5. Create monitoring alerts for:
   - API response time > 5s
   - Error rate > 5%
   - Database connections > 80% of limit
   - Redis memory > 80% of limit

## Rollback Plan

If deployment fails:

1. In Railway dashboard, go to API service → Deployments
2. Find last known working deployment
3. Click "Redeploy"
4. Wait for new deployment to complete

No data is lost during rollback—database and Redis remain unchanged.
