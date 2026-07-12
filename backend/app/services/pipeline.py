from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session
from youtube_transcript_api import YouTubeTranscriptApi

from app.core.config import settings
from app.models import (
    Book,
    BookMention,
    Channel,
    Currency,
    CurrencyMention,
    DateMention,
    DetectedUrl,
    Embedding,
    Entity,
    EntityMention,
    FinancialMetric,
    Framework,
    FrameworkMention,
    Keyword,
    Location,
    LocationMention,
    Product,
    ProductMention,
    ProgrammingLanguage,
    ProgrammingLanguageMention,
    QuoteMention,
    StatisticMention,
    Technology,
    TechnologyMention,
    Topic,
    TopicScore,
    Transcript,
    TranscriptChunk,
    User,
    Video,
    WatchSession,
)
from app.services.embeddings import content_hash, get_embedding_provider
from app.services.metadata import extract_metadata, normalize_text
from app.services.recommendation_graph import rebuild_recommendations_for_user
from app.services.transcripts import (
    TranscriptSegment,
    chunk_transcript,
    clean_transcript_text,
    parse_youtube_transcript,
)

logger = logging.getLogger(__name__)


class WatchEventLike(Protocol):
    youtube_video_id: str
    title: str
    url: str
    description: str | None
    duration_seconds: int | None
    thumbnail_url: str | None
    language: str | None
    started_at: datetime
    ended_at: datetime | None
    last_position_seconds: float
    duration_watched_seconds: float
    completion_ratio: float
    rewatch_count: int
    liked: bool | None
    channel: object


def record_watch_event(db: Session, *, user_id: str, event: WatchEventLike) -> tuple[uuid.UUID, bool]:
    user_uuid = uuid.UUID(user_id)
    user = db.get(User, user_uuid)
    if user is None:
        user = User(id=user_uuid, display_name="Local User")
        db.add(user)

    channel_payload = event.channel
    channel_youtube_id = getattr(channel_payload, "youtube_channel_id", None) or f"unknown:{getattr(channel_payload, 'name', 'Unknown')}"
    channel = db.scalar(select(Channel).where(Channel.youtube_channel_id == channel_youtube_id))
    if channel is None:
        channel = Channel(
            youtube_channel_id=channel_youtube_id,
            name=getattr(channel_payload, "name", None) or "Unknown Channel",
            handle=getattr(channel_payload, "handle", None),
            url=getattr(channel_payload, "url", None),
            thumbnail_url=getattr(channel_payload, "thumbnail_url", None),
        )
        db.add(channel)
        db.flush()

    video = db.scalar(select(Video).where(Video.youtube_video_id == event.youtube_video_id))
    queued = False
    if video is None:
        video = Video(
            youtube_video_id=event.youtube_video_id,
            channel_id=channel.id,
            title=event.title,
            description=event.description,
            duration_seconds=event.duration_seconds,
            url=str(event.url),
            thumbnail_url=event.thumbnail_url,
            language=event.language,
        )
        db.add(video)
        db.flush()
        queued = True
    else:
        video.title = event.title or video.title
        video.channel_id = channel.id
        video.duration_seconds = event.duration_seconds or video.duration_seconds
        video.thumbnail_url = event.thumbnail_url or video.thumbnail_url
        video.language = event.language or video.language
        transcript = db.scalar(select(Transcript).where(Transcript.video_id == video.id))
        queued = transcript is None or transcript.status != "ready"

    watch = WatchSession(
        user_id=user_uuid,
        video_id=video.id,
        started_at=_ensure_tz(event.started_at),
        ended_at=_ensure_tz(event.ended_at) if event.ended_at else None,
        last_position_seconds=max(event.last_position_seconds, 0),
        duration_watched_seconds=max(event.duration_watched_seconds, 0),
        completion_ratio=max(min(event.completion_ratio, 1), 0),
        rewatch_count=max(event.rewatch_count, 0),
        liked=event.liked,
    )
    db.add(watch)
    db.commit()
    return video.id, queued


def process_video(db: Session, *, video_id: str) -> None:
    video_uuid = uuid.UUID(video_id)
    video = db.get(Video, video_uuid)
    if video is None:
        raise ValueError(f"Video not found: {video_id}")
    existing = db.scalar(select(Transcript).where(Transcript.video_id == video_uuid))
    if existing and existing.status == "ready":
        return

    try:
        segments = fetch_transcript(video.youtube_video_id)
    except Exception as exc:  # pragma: no cover - network/provider dependent
        logger.exception("Transcript fetch failed for %s", video.youtube_video_id)
        transcript = existing or Transcript(
            video_id=video_uuid,
            raw_text="",
            cleaned_text="",
            status="failed",
            fetched_at=datetime.now(tz=UTC),
        )
        transcript.status = "failed"
        transcript.error_message = str(exc)
        db.add(transcript)
        db.commit()
        return

    raw_text = " ".join(segment.text for segment in segments)
    cleaned = clean_transcript_text(raw_text)
    transcript = existing or Transcript(video_id=video_uuid, raw_text=raw_text, cleaned_text=cleaned)
    transcript.raw_text = raw_text
    transcript.cleaned_text = cleaned
    transcript.word_count = len(cleaned.split())
    transcript.status = "ready"
    transcript.error_message = None
    transcript.fetched_at = datetime.now(tz=UTC)
    db.add(transcript)
    db.flush()

    db.query(Embedding).filter(Embedding.video_id == video_uuid).delete(synchronize_session=False)
    db.query(TranscriptChunk).filter(TranscriptChunk.video_id == video_uuid).delete(synchronize_session=False)
    db.flush()

    chunks = chunk_transcript(
        segments,
        target_tokens=settings.chunk_target_tokens,
        overlap_tokens=settings.chunk_overlap_tokens,
    )
    chunk_rows: list[TranscriptChunk] = []
    for chunk in chunks:
        chunk_row = TranscriptChunk(
            transcript_id=transcript.id,
            video_id=video_uuid,
            chunk_index=chunk.chunk_index,
            start_seconds=chunk.start_seconds,
            end_seconds=chunk.end_seconds,
            text=chunk.text,
            token_count=chunk.token_count,
        )
        db.add(chunk_row)
        chunk_rows.append(chunk_row)
    db.flush()

    provider = get_embedding_provider()
    vectors = provider.embed_texts([chunk.text for chunk in chunks])
    for chunk_row, vector in zip(chunk_rows, vectors, strict=True):
        db.add(
            Embedding(
                chunk_id=chunk_row.id,
                video_id=video_uuid,
                model=provider.model,
                dimensions=provider.dimensions,
                vector=vector,
                content_hash=content_hash(chunk_row.text),
            )
        )
        _store_chunk_metadata(db, video_id=video_uuid, transcript_id=transcript.id, chunk=chunk_row)

    user_ids = [
        str(row[0])
        for row in db.execute(
            select(WatchSession.user_id).where(WatchSession.video_id == video_uuid).distinct()
        ).tuples()
    ]
    for user_id in user_ids:
        rebuild_recommendations_for_user(db, user_id=user_id, source_video_id=str(video_uuid))

    db.commit()


def fetch_transcript(youtube_video_id: str) -> list[TranscriptSegment]:
    items = YouTubeTranscriptApi.get_transcript(youtube_video_id)
    return parse_youtube_transcript(items)


def _store_chunk_metadata(
    db: Session,
    *,
    video_id: uuid.UUID,
    transcript_id: uuid.UUID,
    chunk: TranscriptChunk,
) -> None:
    extracted = extract_metadata(chunk.text)

    for keyword in extracted.keywords:
        db.add(
            Keyword(
                video_id=video_id,
                chunk_id=chunk.id,
                keyword=keyword.text,
                normalized_keyword=keyword.normalized,
                score=keyword.confidence,
                method="deterministic-frequency",
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
            )
        )

    for quote in extracted.quotes:
        db.add(
            QuoteMention(
                video_id=video_id,
                chunk_id=chunk.id,
                quote_text=quote.text,
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
                confidence=quote.confidence,
            )
        )

    for entity in extracted.entities:
        entity_row = _get_or_create_entity(db, entity.text, entity.normalized, entity.entity_type)
        db.add(
            EntityMention(
                entity_id=entity_row.id,
                video_id=video_id,
                transcript_id=transcript_id,
                chunk_id=chunk.id,
                text_span=entity.text,
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
                char_start=entity.start_char,
                char_end=entity.end_char,
                confidence=entity.confidence,
                extractor="deterministic",
            )
        )

    for url in extracted.urls:
        db.add(
            DetectedUrl(
                video_id=video_id,
                chunk_id=chunk.id,
                url=url.text,
                domain=url.domain,
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
            )
        )

    for topic in extracted.topics:
        topic_row = _get_or_create_topic(db, topic.normalized)
        db.add(
            TopicScore(
                topic_id=topic_row.id,
                video_id=video_id,
                chunk_id=chunk.id,
                score=topic.confidence,
                method="metadata-extraction",
            )
        )

    for book in extracted.books:
        book_row = _get_or_create_book(db, book.text, book.author)
        db.add(
            BookMention(
                book_id=book_row.id,
                video_id=video_id,
                chunk_id=chunk.id,
                mention_text=book.text,
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
                confidence=book.confidence,
            )
        )

    for framework in extracted.frameworks:
        framework_row = _get_or_create_named(db, Framework, framework.text, category="business")
        db.add(
            FrameworkMention(
                framework_id=framework_row.id,
                video_id=video_id,
                chunk_id=chunk.id,
                mention_text=framework.text,
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
            )
        )

    for technology in extracted.technologies:
        technology_row = _get_or_create_named(db, Technology, technology.text, category="technology")
        db.add(
            TechnologyMention(
                technology_id=technology_row.id,
                video_id=video_id,
                chunk_id=chunk.id,
                mention_text=technology.text,
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
            )
        )

    for language in extracted.programming_languages:
        language_row = _get_or_create_named(db, ProgrammingLanguage, language.text)
        db.add(
            ProgrammingLanguageMention(
                programming_language_id=language_row.id,
                video_id=video_id,
                chunk_id=chunk.id,
                mention_text=language.text,
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
            )
        )

    for product in extracted.products:
        product_row = _get_or_create_named(db, Product, product.text)
        db.add(
            ProductMention(
                product_id=product_row.id,
                video_id=video_id,
                chunk_id=chunk.id,
                mention_text=product.text,
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
            )
        )

    for location in extracted.locations:
        location_row = _get_or_create_location(db, location.text)
        db.add(
            LocationMention(
                location_id=location_row.id,
                video_id=video_id,
                chunk_id=chunk.id,
                mention_text=location.text,
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
            )
        )

    for currency in extracted.currencies:
        currency_row = _get_or_create_currency(db, currency.code or "USD")
        db.add(
            CurrencyMention(
                currency_id=currency_row.id,
                video_id=video_id,
                chunk_id=chunk.id,
                mention_text=currency.text,
                amount=currency.amount,
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
            )
        )

    for metric in extracted.financial_metrics:
        currency_row = _currency_from_unit(db, metric.unit)
        db.add(
            FinancialMetric(
                video_id=video_id,
                chunk_id=chunk.id,
                metric_name=metric.label or "financial_metric",
                value=metric.value,
                unit=metric.unit,
                currency_id=currency_row.id if currency_row else None,
                mention_text=metric.text,
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
            )
        )

    for statistic in extracted.statistics:
        db.add(
            StatisticMention(
                video_id=video_id,
                chunk_id=chunk.id,
                label=statistic.label,
                value=statistic.value,
                unit=statistic.unit,
                mention_text=statistic.text,
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
            )
        )

    for date_mention in extracted.dates:
        db.add(
            DateMention(
                video_id=video_id,
                chunk_id=chunk.id,
                date_value=date_mention.date_value,
                mention_text=date_mention.text,
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
            )
        )


def _get_or_create_entity(db: Session, name: str, normalized: str, entity_type: str) -> Entity:
    entity = db.scalar(
        select(Entity).where(Entity.normalized_name == normalized, Entity.entity_type == entity_type)
    )
    if entity:
        return entity
    entity = Entity(name=name, normalized_name=normalized, entity_type=entity_type)
    db.add(entity)
    db.flush()
    return entity


def _get_or_create_topic(db: Session, normalized_name: str) -> Topic:
    slug = normalized_name.replace(" ", "-")
    topic = db.scalar(select(Topic).where(Topic.slug == slug))
    if topic:
        return topic
    topic = Topic(slug=slug, name=normalized_name.title())
    db.add(topic)
    db.flush()
    return topic


def _get_or_create_book(db: Session, title: str, author: str | None) -> Book:
    normalized = normalize_text(title)
    book = db.scalar(select(Book).where(Book.normalized_title == normalized))
    if book:
        return book
    book = Book(title=title, normalized_title=normalized, author=author)
    db.add(book)
    db.flush()
    return book


def _get_or_create_named(db: Session, model: type, name: str, **extra):
    normalized = normalize_text(name)
    row = db.scalar(select(model).where(model.normalized_name == normalized))
    if row:
        return row
    row = model(name=name, normalized_name=normalized, **extra)
    db.add(row)
    db.flush()
    return row


def _get_or_create_location(db: Session, name: str) -> Location:
    normalized = normalize_text(name)
    row = db.scalar(select(Location).where(Location.normalized_name == normalized))
    if row:
        return row
    row = Location(name=name, normalized_name=normalized)
    db.add(row)
    db.flush()
    return row


def _get_or_create_currency(db: Session, code: str) -> Currency:
    names = {
        "USD": ("$", "US dollar"),
        "EUR": ("€", "Euro"),
        "GBP": ("£", "British pound"),
        "INR": ("₹", "Indian rupee"),
    }
    normalized_code = code.upper()
    row = db.scalar(select(Currency).where(Currency.code == normalized_code))
    if row:
        return row
    symbol, name = names.get(normalized_code, (None, normalized_code))
    row = Currency(code=normalized_code, symbol=symbol, name=name)
    db.add(row)
    db.flush()
    return row


def _currency_from_unit(db: Session, unit: str | None) -> Currency | None:
    if unit in {"USD", "EUR", "GBP", "INR"}:
        return _get_or_create_currency(db, unit)
    return None


def _ensure_tz(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value
