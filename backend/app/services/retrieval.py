from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.intent_classifier import classify_intent


@dataclass(frozen=True)
class RetrievalFilters:
    creator: str | None = None
    channel_id: str | None = None
    entity: str | None = None
    topic: str | None = None
    after: datetime | None = None
    before: datetime | None = None
    watched_only: bool = True
    limit: int = 20


@dataclass(frozen=True)
class RetrievalCandidate:
    chunk_id: str
    video_id: str
    title: str
    channel_name: str | None
    text: str
    start_seconds: float
    end_seconds: float
    youtube_video_id: str
    semantic_score: float = 0.0
    lexical_score: float = 0.0
    keyword_overlap: float = 0.0
    completion_ratio: float = 0.0
    rewatch_count: int = 0
    watched_at: datetime | None = None
    creator_affinity: float = 0.0
    liked: bool | None = None
    final_score: float = 0.0
    debug: dict[str, float] = field(default_factory=dict)

    @property
    def timestamp_url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.youtube_video_id}&t={int(self.start_seconds)}s"


@dataclass(frozen=True)
class RankingWeights:
    semantic: float = 0.42
    lexical: float = 0.24
    keyword: float = 0.10
    completion: float = 0.07
    rewatch: float = 0.05
    recency: float = 0.05
    creator_affinity: float = 0.04
    like: float = 0.03

    @classmethod
    def from_mapping(cls, values: dict[str, Any] | None = None) -> RankingWeights:
        merged = dict(settings.ranking_weights)
        if values:
            merged.update({key: float(value) for key, value in values.items() if key in merged})
        return cls(**merged)


@dataclass(frozen=True)
class Intent:
    name: str
    filters: RetrievalFilters


def detect_intent(question: str) -> Intent:
    classification = classify_intent(question)
    filters = RetrievalFilters(
        after=classification.filters.after,
        before=classification.filters.before,
    )
    return Intent(classification.intent, filters)


def rank_candidates(
    candidates: list[RetrievalCandidate],
    *,
    weights: RankingWeights | None = None,
    now: datetime | None = None,
) -> list[RetrievalCandidate]:
    rank_weights = weights or RankingWeights.from_mapping()
    scored = [
        _with_score(candidate, weights=rank_weights, now=now or datetime.now(tz=UTC))
        for candidate in candidates
    ]
    return sorted(scored, key=lambda candidate: candidate.final_score, reverse=True)


def build_context(candidates: list[RetrievalCandidate], *, max_chunks: int = 8) -> str:
    lines: list[str] = []
    for index, candidate in enumerate(candidates[:max_chunks], start=1):
        timestamp = _format_timestamp(candidate.start_seconds)
        lines.append(
            f"[{index}] {candidate.title} ({candidate.channel_name or 'Unknown'}, {timestamp})\n"
            f"URL: {candidate.timestamp_url}\n"
            f"Evidence: {candidate.text}"
        )
    return "\n\n".join(lines)


def hybrid_search(
    db: Session,
    *,
    user_id: str,
    query: str,
    query_embedding: list[float],
    filters: RetrievalFilters,
) -> list[RetrievalCandidate]:
    params: dict[str, Any] = {
        "user_id": uuid.UUID(user_id),
        "query": query,
        "query_embedding": _vector_literal(query_embedding),
        "limit": filters.limit,
        "after": filters.after,
        "before": filters.before,
        "creator": filters.creator,
        "entity": filters.entity,
        "topic": filters.topic,
    }
    rows = db.execute(text(HYBRID_SEARCH_SQL), params).mappings().all()
    return [
        RetrievalCandidate(
            chunk_id=str(row["chunk_id"]),
            video_id=str(row["video_id"]),
            title=row["title"],
            channel_name=row["channel_name"],
            text=row["text"],
            start_seconds=float(row["start_seconds"]),
            end_seconds=float(row["end_seconds"]),
            youtube_video_id=row["youtube_video_id"],
            semantic_score=float(row["semantic_score"] or 0),
            lexical_score=float(row["lexical_score"] or 0),
            keyword_overlap=float(row["keyword_overlap"] or 0),
            completion_ratio=float(row["completion_ratio"] or 0),
            rewatch_count=int(row["rewatch_count"] or 0),
            watched_at=row["watched_at"],
            creator_affinity=float(row["creator_affinity"] or 0),
            liked=row["liked"],
        )
        for row in rows
    ]


HYBRID_SEARCH_SQL = """
WITH watched AS (
    SELECT
        ws.video_id,
        max(ws.started_at) AS watched_at,
        max(ws.completion_ratio) AS completion_ratio,
        max(ws.rewatch_count) AS rewatch_count,
        bool_or(coalesce(ws.liked, false)) AS liked
    FROM watch_sessions ws
    WHERE ws.user_id = :user_id
    GROUP BY ws.video_id
),
creator_affinity AS (
    SELECT
        v.channel_id,
        count(*)::double precision / greatest(
            (SELECT count(*) FROM watch_sessions WHERE user_id = :user_id),
            1
        ) AS affinity
    FROM watch_sessions ws
    JOIN videos v ON v.id = ws.video_id
    WHERE ws.user_id = :user_id
    GROUP BY v.channel_id
),
semantic_matches AS (
    SELECT
        e.chunk_id,
        1 - (e.vector <=> CAST(:query_embedding AS vector)) AS semantic_score,
        tc.video_id
    FROM embeddings e
    JOIN transcript_chunks tc ON tc.id = e.chunk_id
    WHERE tc.video_id IN (SELECT video_id FROM watched)
    ORDER BY e.vector <=> CAST(:query_embedding AS vector)
    LIMIT :limit * 4
),
lexical_matches AS (
    SELECT
        tc.id AS chunk_id,
        ts_rank_cd(tc.search_vector, plainto_tsquery('english', :query)) AS lexical_score
    FROM transcript_chunks tc
    WHERE tc.video_id IN (SELECT video_id FROM watched)
      AND tc.search_vector @@ plainto_tsquery('english', :query)
    ORDER BY lexical_score DESC
    LIMIT :limit * 4
),
keyword_matches AS (
    SELECT
        k.chunk_id,
        count(*)::double precision AS keyword_overlap
    FROM keywords k
    WHERE plainto_tsquery('english', :query) @@ to_tsvector('english', k.normalized_keyword)
    GROUP BY k.chunk_id
)
SELECT
    tc.id AS chunk_id,
    tc.video_id,
    tc.text,
    tc.start_seconds,
    tc.end_seconds,
    v.title,
    v.youtube_video_id,
    c.name AS channel_name,
    coalesce(sm.semantic_score, 0) AS semantic_score,
    coalesce(lm.lexical_score, 0) AS lexical_score,
    coalesce(km.keyword_overlap, 0) AS keyword_overlap,
    coalesce(w.completion_ratio, 0) AS completion_ratio,
    coalesce(w.rewatch_count, 0) AS rewatch_count,
    w.watched_at,
    coalesce(ca.affinity, 0) AS creator_affinity,
    w.liked
FROM transcript_chunks tc
JOIN videos v ON v.id = tc.video_id
LEFT JOIN channels c ON c.id = v.channel_id
LEFT JOIN watched w ON w.video_id = v.id
LEFT JOIN creator_affinity ca ON ca.channel_id = v.channel_id
LEFT JOIN semantic_matches sm ON sm.chunk_id = tc.id
LEFT JOIN lexical_matches lm ON lm.chunk_id = tc.id
LEFT JOIN keyword_matches km ON km.chunk_id = tc.id
WHERE (sm.chunk_id IS NOT NULL OR lm.chunk_id IS NOT NULL OR km.chunk_id IS NOT NULL)
  AND (:after IS NULL OR coalesce(w.watched_at, v.published_at) >= :after)
  AND (:before IS NULL OR coalesce(w.watched_at, v.published_at) <= :before)
  AND (:creator IS NULL OR c.name ILIKE '%' || :creator || '%')
  AND (:topic IS NULL OR EXISTS (
      SELECT 1
      FROM topic_scores ts
      JOIN topics t ON t.id = ts.topic_id
      WHERE ts.video_id = v.id AND t.slug = :topic
  ))
  AND (:entity IS NULL OR EXISTS (
      SELECT 1
      FROM entity_mentions em
      JOIN entities en ON en.id = em.entity_id
      WHERE em.chunk_id = tc.id AND en.normalized_name = lower(:entity)
  ))
ORDER BY
    coalesce(sm.semantic_score, 0) DESC,
    coalesce(lm.lexical_score, 0) DESC
LIMIT :limit;
"""


def _with_score(
    candidate: RetrievalCandidate,
    *,
    weights: RankingWeights,
    now: datetime,
) -> RetrievalCandidate:
    recency = _recency_score(candidate.watched_at, now=now)
    rewatch = min(math.log1p(max(candidate.rewatch_count, 0)) / math.log(6), 1.0)
    like = 1.0 if candidate.liked else 0.0
    semantic = _clamp01(candidate.semantic_score)
    lexical = _clamp01(candidate.lexical_score)
    keyword = min(candidate.keyword_overlap / 5, 1.0)
    completion = _clamp01(candidate.completion_ratio)
    creator = _clamp01(candidate.creator_affinity)
    final = (
        weights.semantic * semantic
        + weights.lexical * lexical
        + weights.keyword * keyword
        + weights.completion * completion
        + weights.rewatch * rewatch
        + weights.recency * recency
        + weights.creator_affinity * creator
        + weights.like * like
    )
    return RetrievalCandidate(
        **{
            **candidate.__dict__,
            "final_score": round(final, 6),
            "debug": {
                "semantic": semantic,
                "lexical": lexical,
                "keyword": keyword,
                "completion": completion,
                "rewatch": rewatch,
                "recency": recency,
                "creator_affinity": creator,
                "like": like,
            },
        }
    )


def _recency_score(watched_at: datetime | None, *, now: datetime) -> float:
    if watched_at is None:
        return 0.0
    if watched_at.tzinfo is None:
        watched_at = watched_at.replace(tzinfo=UTC)
    age_days = max((now - watched_at).total_seconds() / 86_400, 0)
    return math.exp(-age_days / 180)


def _format_timestamp(seconds: float) -> str:
    total_seconds = int(seconds)
    minutes, second = divmod(total_seconds, 60)
    hour, minute = divmod(minutes, 60)
    if hour:
        return f"{hour}:{minute:02d}:{second:02d}"
    return f"{minute}:{second:02d}"


def _clamp01(value: float) -> float:
    return min(max(value, 0.0), 1.0)


def _vector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{value:.8f}" for value in values) + "]"
