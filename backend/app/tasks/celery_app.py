from __future__ import annotations

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "youtube_brain",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks.ingestion"],
)

celery_app.conf.update(
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_time_limit=120,
    task_soft_time_limit=90,
)
