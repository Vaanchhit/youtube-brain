# Run migrations and start FastAPI backend
api: cd backend && alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT

# Celery worker for async ingestion and indexing
worker: cd backend && celery -A app.tasks.celery_app worker --loglevel=INFO
