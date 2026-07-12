from __future__ import annotations

from app.db.session import SessionLocal
from app.services.pipeline import process_video
from app.tasks.celery_app import celery_app


@celery_app.task(name="videos.process")
def process_video_task(video_id: str) -> None:
    db = SessionLocal()
    try:
        process_video(db, video_id=video_id)
    finally:
        db.close()
