from __future__ import annotations

import logging
import secrets
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, Security
from fastapi.security import APIKeyHeader
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import (
    Book,
    BookMention,
    Channel,
    Entity,
    EntityMention,
    Recommendation,
    RetrievalLog,
    Topic,
    TopicScore,
    TranscriptChunk,
    Video,
    WatchSession,
)
from app.schemas.api import (
    ChatRequest,
    ChatResponse,
    EvidenceItem,
    FacetItem,
    RecommendationItem,
    RecommendationResponse,
    RelatedVideoItem,
    RetrievalFeedback,
    RetrievalFilterIn,
    SearchRequest,
    SearchResponse,
    StatisticsSummary,
    TimelineItem,
    WatchEventCreate,
    WatchEventResponse,
)
from app.services.embeddings import get_embedding_provider
from app.services.llm import GeminiAnswerGenerator
from app.services.pipeline import record_watch_event
from app.services.query_planner import answer_statistic, plan_query
from app.services.retrieval import (
    RetrievalFilters,
    build_context,
    hybrid_search,
    rank_candidates,
)
from app.tasks.ingestion import process_video_task

router = APIRouter(prefix="/api/v1")
logger = logging.getLogger(__name__)
api_key_header = APIKeyHeader(name="Authorization", auto_error=False)


def get_api_key(key: str | None = Security(api_key_header)) -> str:
    if not settings.api_key:
        return ""
    if not key:
        raise HTTPException(status_code=403, detail="Missing or invalid API key")
    scheme, _, token = key.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=403, detail="Invalid API key")
    if not secrets.compare_digest(token, settings.api_key):
        raise HTTPException(status_code=403, detail="Invalid API key")
    return key


@router.post("/watch-events", response_model=WatchEventResponse, dependencies=[Depends(get_api_key)])
def create_watch_event(
    payload: WatchEventCreate, db: Session = Depends(get_db)
) -> WatchEventResponse:
    video_id, queued = record_watch_event(db, user_id=settings.default_user_id, event=payload)
    if queued:
        try:
            process_video_task.delay(str(video_id))
        except Exception:  # pragma: no cover - broker availability is environment dependent
            logger.exception("Could not enqueue transcript processing for %s", video_id)
            queued = False
    return WatchEventResponse(video_id=video_id, queued=queued)


@router.post("/search", response_model=SearchResponse, dependencies=[Depends(get_api_key)])
def search(payload: SearchRequest, db: Session = Depends(get_db)) -> SearchResponse:
    started = time.perf_counter()
    candidates = _retrieve(db, payload.query, payload.filters)
    evidence = [_to_evidence(db, candidate) for candidate in candidates]
    return SearchResponse(
        query=payload.query,
        results=evidence,
        latency_ms=int((time.perf_counter() - started) * 1000),
    )


@router.post("/chat", response_model=ChatResponse, dependencies=[Depends(get_api_key)])
def chat(payload: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
    started = time.perf_counter()
    plan = plan_query(payload.question)
    if plan.mode == "statistics":
        statistic = answer_statistic(db, user_id=settings.default_user_id, plan=plan)
        return ChatResponse(
            answer=statistic.answer,
            intent=plan.statistic_kind or "statistics",
            evidence=[],
            follow_up_questions=_follow_ups(plan.search_query),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    candidates = _retrieve(db, plan.search_query, payload.filters)
    context = build_context(candidates)
    if not candidates:
        answer = "I could not find matching evidence in your watched YouTube history."
    elif settings.gemini_api_key:
        answer = GeminiAnswerGenerator().answer(question=payload.question, context=context)
    else:
        answer = (
            f"I found {len(candidates)} relevant watched video match"
            f"{'es' if len(candidates) != 1 else ''}. "
            "The strongest timestamped evidence is below."
        )
    _log_retrieval(db, question=payload.question, intent=plan.mode, candidates=candidates)
    return ChatResponse(
        answer=answer,
        intent=plan.mode,
        evidence=[_to_evidence(db, candidate) for candidate in candidates],
        follow_up_questions=_follow_ups(plan.search_query),
        latency_ms=int((time.perf_counter() - started) * 1000),
    )


@router.get("/timeline", response_model=list[TimelineItem], dependencies=[Depends(get_api_key)])
def timeline(db: Session = Depends(get_db), limit: int = 50) -> list[TimelineItem]:
    rows = (
        db.execute(
            select(
                Video.id,
                Video.youtube_video_id,
                Video.title,
                Channel.name,
                WatchSession.started_at,
                WatchSession.completion_ratio,
                Video.url,
            )
            .join(WatchSession, WatchSession.video_id == Video.id)
            .outerjoin(Channel, Channel.id == Video.channel_id)
            .where(WatchSession.user_id == uuid.UUID(settings.default_user_id))
            .order_by(desc(WatchSession.started_at))
            .limit(limit)
        )
        .tuples()
        .all()
    )
    return [
        TimelineItem(
            video_id=row[0],
            youtube_video_id=row[1],
            title=row[2],
            channel_name=row[3],
            watched_at=row[4],
            completion_ratio=row[5],
            url=row[6],
        )
        for row in rows
    ]


@router.get("/topics", response_model=list[FacetItem])
def topics(db: Session = Depends(get_db), limit: int = 50) -> list[FacetItem]:
    rows = (
        db.execute(
            select(Topic.name, func.count(TopicScore.id))
            .join(TopicScore, TopicScore.topic_id == Topic.id)
            .group_by(Topic.name)
            .order_by(desc(func.count(TopicScore.id)))
            .limit(limit)
        )
        .tuples()
        .all()
    )
    return [FacetItem(name=row[0], count=row[1]) for row in rows]


@router.get("/entities/{entity_type}", response_model=list[FacetItem])
def entities(entity_type: str, db: Session = Depends(get_db), limit: int = 50) -> list[FacetItem]:
    rows = (
        db.execute(
            select(Entity.name, func.count(EntityMention.id))
            .join(EntityMention, EntityMention.entity_id == Entity.id)
            .where(Entity.entity_type == entity_type)
            .group_by(Entity.name)
            .order_by(desc(func.count(EntityMention.id)))
            .limit(limit)
        )
        .tuples()
        .all()
    )
    return [FacetItem(name=row[0], count=row[1]) for row in rows]


@router.get("/books", response_model=list[FacetItem])
def books(db: Session = Depends(get_db), limit: int = 50) -> list[FacetItem]:
    rows = (
        db.execute(
            select(Book.title, func.count(BookMention.id))
            .join(BookMention, BookMention.book_id == Book.id)
            .group_by(Book.title)
            .order_by(desc(func.count(BookMention.id)))
            .limit(limit)
        )
        .tuples()
        .all()
    )
    return [FacetItem(name=row[0], count=row[1]) for row in rows]


@router.get("/statistics", response_model=StatisticsSummary)
def statistics(db: Session = Depends(get_db)) -> StatisticsSummary:
    user_uuid = uuid.UUID(settings.default_user_id)
    videos_watched = db.scalar(
        select(func.count(func.distinct(WatchSession.video_id))).where(WatchSession.user_id == user_uuid)
    ) or 0
    watch_sessions = db.scalar(select(func.count(WatchSession.id)).where(WatchSession.user_id == user_uuid)) or 0
    transcript_chunks = db.scalar(select(func.count(TranscriptChunk.id))) or 0
    channels = db.scalar(select(func.count(Channel.id))) or 0
    top_rows = (
        db.execute(
            select(Channel.name, func.count(WatchSession.id))
            .join(Video, Video.channel_id == Channel.id)
            .join(WatchSession, WatchSession.video_id == Video.id)
            .where(WatchSession.user_id == user_uuid)
            .group_by(Channel.name)
            .order_by(desc(func.count(WatchSession.id)))
            .limit(8)
        )
        .tuples()
        .all()
    )
    return StatisticsSummary(
        videos_watched=videos_watched,
        watch_sessions=watch_sessions,
        transcript_chunks=transcript_chunks,
        channels=channels,
        top_creators=[FacetItem(name=row[0], count=row[1]) for row in top_rows],
    )


@router.get("/recommendations", response_model=RecommendationResponse)
def recommendations(db: Session = Depends(get_db), limit: int = 20) -> RecommendationResponse:
    rows = (
        db.execute(
            select(
                Recommendation,
                Video.title,
                Video.youtube_video_id,
                Video.thumbnail_url,
                Video.url,
                Channel.name,
            )
            .outerjoin(Video, Video.id == Recommendation.recommended_video_id)
            .outerjoin(Channel, Channel.id == Video.channel_id)
            .where(Recommendation.user_id == uuid.UUID(settings.default_user_id))
            .order_by(desc(Recommendation.score))
            .limit(limit)
        )
        .all()
    )
    return RecommendationResponse(
        items=[
            RecommendationItem(
                id=row[0].id,
                title=row[1],
                category=row[0].category,
                reason=row[0].reason,
                score=row[0].score,
                video_id=row[0].recommended_video_id,
                youtube_video_id=row[2],
                thumbnail_url=row[3],
                url=row[4],
                channel_name=row[5],
                external_video_id=row[0].external_video_id,
                source_video_id=row[0].source_video_id,
                features=row[0].features,
            )
            for row in rows
        ]
    )


@router.post("/retrieval-feedback")
def retrieval_feedback(payload: RetrievalFeedback, db: Session = Depends(get_db)) -> dict[str, bool]:
    if payload.retrieval_log_id:
        log = db.get(RetrievalLog, payload.retrieval_log_id)
        if log:
            log.feedback = payload.feedback
            log.clicked_timestamp_seconds = payload.clicked_timestamp_seconds
            db.commit()
    return {"ok": True}


def _retrieve(db: Session, query: str, filters: RetrievalFilterIn):
    provider = _embedding_provider()
    query_embedding = provider.embed_texts([query])[0]
    retrieval_filters = RetrievalFilters(
        creator=filters.creator,
        entity=filters.entity,
        topic=filters.topic,
        after=filters.after,
        before=filters.before,
        limit=filters.limit,
    )
    candidates = hybrid_search(
        db,
        user_id=settings.default_user_id,
        query=query,
        query_embedding=query_embedding,
        filters=retrieval_filters,
    )
    return rank_candidates(candidates)


def _embedding_provider():
    return get_embedding_provider()


def _to_evidence(db: Session, candidate) -> EvidenceItem:
    return EvidenceItem(
        chunk_id=candidate.chunk_id,
        video_id=candidate.video_id,
        youtube_video_id=candidate.youtube_video_id,
        title=candidate.title,
        channel_name=candidate.channel_name,
        thumbnail_url=candidate.thumbnail_url,
        video_url=candidate.video_url,
        text=candidate.text,
        start_seconds=candidate.start_seconds,
        end_seconds=candidate.end_seconds,
        timestamp_url=candidate.timestamp_url,
        confidence_score=candidate.confidence_score,
        match_reason=candidate.match_reason,
        final_score=candidate.final_score,
        semantic_score=candidate.semantic_score,
        lexical_score=candidate.lexical_score,
        keyword_overlap=candidate.keyword_overlap,
        related_videos=_related_videos(db, candidate.video_id),
    )


def _log_retrieval(db: Session, *, question: str, intent: str, candidates) -> None:
    for rank, candidate in enumerate(candidates, start=1):
        db.add(
            RetrievalLog(
                user_id=uuid.UUID(settings.default_user_id),
                query=question,
                intent=intent,
                filters={},
                chunk_id=uuid.UUID(candidate.chunk_id),
                video_id=uuid.UUID(candidate.video_id),
                rank=rank,
                semantic_score=candidate.semantic_score,
                lexical_score=candidate.lexical_score,
                metadata_score=candidate.keyword_overlap,
                watch_score=candidate.debug.get("completion", 0),
                final_score=candidate.final_score,
            )
        )
    db.commit()


def _related_videos(db: Session, source_video_id: str, limit: int = 3) -> list[RelatedVideoItem]:
    source_uuid = uuid.UUID(source_video_id)
    rows = (
        db.execute(
            select(
                Video.id,
                Video.youtube_video_id,
                Video.title,
                Channel.name,
                Video.thumbnail_url,
                Video.url,
                Recommendation.reason,
                Recommendation.score,
            )
            .join(Recommendation, Recommendation.recommended_video_id == Video.id)
            .outerjoin(Channel, Channel.id == Video.channel_id)
            .where(
                Recommendation.user_id == uuid.UUID(settings.default_user_id),
                Recommendation.source_video_id == source_uuid,
                Recommendation.category == "watched_similar",
            )
            .order_by(desc(Recommendation.score))
            .limit(limit)
        )
        .tuples()
        .all()
    )
    return [
        RelatedVideoItem(
            video_id=str(row[0]),
            youtube_video_id=row[1],
            title=row[2],
            channel_name=row[3],
            thumbnail_url=row[4],
            url=row[5],
            reason=row[6],
            score=row[7],
        )
        for row in rows
    ]


def _follow_ups(subject: str) -> list[str]:
    topic = subject or "this"
    return [
        f"What are the best clips about {topic}?",
        f"Which creators mention {topic} most?",
        f"Recommend something related to {topic}.",
    ]
