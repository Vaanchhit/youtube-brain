from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl


class ChannelIn(BaseModel):
    youtube_channel_id: str | None = None
    name: str = "Unknown Channel"
    handle: str | None = None
    url: str | None = None
    thumbnail_url: str | None = None


class WatchEventCreate(BaseModel):
    youtube_video_id: str = Field(min_length=5, max_length=32)
    title: str
    url: HttpUrl | str
    channel: ChannelIn = Field(default_factory=ChannelIn)
    description: str | None = None
    duration_seconds: int | None = None
    thumbnail_url: str | None = None
    language: str | None = None
    started_at: datetime
    ended_at: datetime | None = None
    last_position_seconds: float = 0
    duration_watched_seconds: float = 0
    completion_ratio: float = 0
    rewatch_count: int = 0
    liked: bool | None = None


class WatchEventResponse(BaseModel):
    video_id: UUID
    queued: bool


class RetrievalFilterIn(BaseModel):
    creator: str | None = None
    entity: str | None = None
    topic: str | None = None
    after: datetime | None = None
    before: datetime | None = None
    limit: int = Field(default=20, ge=1, le=50)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    filters: RetrievalFilterIn = Field(default_factory=RetrievalFilterIn)


class RelatedVideoItem(BaseModel):
    video_id: str
    youtube_video_id: str
    title: str
    channel_name: str | None = None
    thumbnail_url: str | None = None
    url: str
    reason: str
    score: float


class EvidenceItem(BaseModel):
    chunk_id: str
    video_id: str
    youtube_video_id: str
    title: str
    channel_name: str | None
    thumbnail_url: str | None = None
    video_url: str | None = None
    text: str
    start_seconds: float
    end_seconds: float
    timestamp_url: str
    confidence_score: float
    match_reason: str
    final_score: float
    semantic_score: float
    lexical_score: float
    keyword_overlap: float
    related_videos: list[RelatedVideoItem] = Field(default_factory=list)


class SearchResponse(BaseModel):
    query: str
    results: list[EvidenceItem]
    latency_ms: int


class ChatRequest(BaseModel):
    question: str = Field(min_length=1)
    chat_session_id: UUID | None = None
    filters: RetrievalFilterIn = Field(default_factory=RetrievalFilterIn)


class ChatResponse(BaseModel):
    answer: str
    intent: str
    evidence: list[EvidenceItem]
    follow_up_questions: list[str] = Field(default_factory=list)
    latency_ms: int


class RecommendationItem(BaseModel):
    id: UUID
    title: str | None = None
    category: str
    reason: str
    score: float
    video_id: UUID | None = None
    youtube_video_id: str | None = None
    channel_name: str | None = None
    thumbnail_url: str | None = None
    url: str | None = None
    external_video_id: str | None = None
    source_video_id: UUID | None = None
    features: dict[str, Any]


class RecommendationResponse(BaseModel):
    items: list[RecommendationItem]


class TimelineItem(BaseModel):
    video_id: UUID
    youtube_video_id: str
    title: str
    channel_name: str | None
    watched_at: datetime
    completion_ratio: float
    url: str


class FacetItem(BaseModel):
    name: str
    count: int


class StatisticsSummary(BaseModel):
    videos_watched: int
    watch_sessions: int
    transcript_chunks: int
    channels: int
    top_creators: list[FacetItem]


class RetrievalFeedback(BaseModel):
    retrieval_log_id: UUID | None = None
    chunk_id: UUID | None = None
    feedback: str
    clicked_timestamp_seconds: float | None = None
