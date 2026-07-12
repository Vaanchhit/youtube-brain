from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.intent_classifier import classify_intent


@dataclass(frozen=True)
class QueryPlan:
    mode: str
    question: str
    search_query: str
    statistic_kind: str | None = None
    filters: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class StatisticAnswer:
    answer: str
    rows: list[dict[str, Any]] = field(default_factory=list)


def plan_query(question: str) -> QueryPlan:
    classification = classify_intent(question)
    return QueryPlan(
        mode=classification.intent,
        question=question,
        search_query=classification.search_query,
        statistic_kind=classification.statistic_kind,
        filters=classification.filters.as_dict(),
    )


def answer_statistic(db: Session, *, user_id: str, plan: QueryPlan) -> StatisticAnswer:
    user_uuid = uuid.UUID(user_id)
    subject = plan.search_query.strip()
    if plan.statistic_kind == "top_creators":
        rows = _top_creators(db, user_uuid, subject)
        if not rows:
            return StatisticAnswer("I could not find watched videos matching that creator/topic.")
        leader = rows[0]
        answer = (
            f"You have watched {leader['watch_count']} videos from {leader['creator']}, "
            f"about {_duration_phrase(leader['seconds'])} of watch time."
        )
        return StatisticAnswer(answer, rows)

    if plan.statistic_kind == "video_count":
        row = _video_count(db, user_uuid, subject)
        count = int(row["video_count"] or 0)
        answer = f"You have watched {count} video{'s' if count != 1 else ''}"
        if subject:
            answer += f" about {subject}"
        answer += "."
        return StatisticAnswer(answer, [row])

    row = _watch_time(db, user_uuid, subject)
    seconds = float(row["seconds"] or 0)
    answer = f"You have spent about {_duration_phrase(seconds)} watching"
    if subject:
        answer += f" videos about {subject}"
    answer += "."
    return StatisticAnswer(answer, [row])


def _top_creators(db: Session, user_id: uuid.UUID, subject: str) -> list[dict[str, Any]]:
    rows = (
        db.execute(
            text(
                """
                SELECT
                    coalesce(c.name, 'Unknown creator') AS creator,
                    count(distinct ws.video_id) AS watch_count,
                    coalesce(sum(ws.duration_watched_seconds), 0) AS seconds
                FROM watch_sessions ws
                JOIN videos v ON v.id = ws.video_id
                LEFT JOIN channels c ON c.id = v.channel_id
                WHERE ws.user_id = :user_id
                  AND (
                    :subject = ''
                    OR v.title ILIKE '%' || :subject || '%'
                    OR EXISTS (
                        SELECT 1
                        FROM transcript_chunks tc
                        WHERE tc.video_id = v.id
                          AND tc.search_vector @@ plainto_tsquery('english', :subject)
                    )
                    OR EXISTS (
                        SELECT 1
                        FROM keywords k
                        WHERE k.video_id = v.id
                          AND k.normalized_keyword ILIKE '%' || :subject || '%'
                    )
                  )
                GROUP BY c.name
                ORDER BY watch_count DESC, seconds DESC
                LIMIT 5
                """
            ),
            {"user_id": user_id, "subject": subject},
        )
        .mappings()
        .all()
    )
    return [dict(row) for row in rows]


def _video_count(db: Session, user_id: uuid.UUID, subject: str) -> dict[str, Any]:
    row = db.execute(
        text(
            """
            SELECT count(distinct ws.video_id) AS video_count
            FROM watch_sessions ws
            JOIN videos v ON v.id = ws.video_id
            WHERE ws.user_id = :user_id
              AND (
                :subject = ''
                OR v.title ILIKE '%' || :subject || '%'
                OR EXISTS (
                    SELECT 1
                    FROM transcript_chunks tc
                    WHERE tc.video_id = v.id
                      AND tc.search_vector @@ plainto_tsquery('english', :subject)
                )
                OR EXISTS (
                    SELECT 1
                    FROM keywords k
                    WHERE k.video_id = v.id
                      AND k.normalized_keyword ILIKE '%' || :subject || '%'
                )
              )
            """
        ),
        {"user_id": user_id, "subject": subject},
    ).mappings().one()
    return dict(row)


def _watch_time(db: Session, user_id: uuid.UUID, subject: str) -> dict[str, Any]:
    row = db.execute(
        text(
            """
            SELECT coalesce(sum(ws.duration_watched_seconds), 0) AS seconds
            FROM watch_sessions ws
            JOIN videos v ON v.id = ws.video_id
            WHERE ws.user_id = :user_id
              AND (
                :subject = ''
                OR v.title ILIKE '%' || :subject || '%'
                OR EXISTS (
                    SELECT 1
                    FROM transcript_chunks tc
                    WHERE tc.video_id = v.id
                      AND tc.search_vector @@ plainto_tsquery('english', :subject)
                )
                OR EXISTS (
                    SELECT 1
                    FROM keywords k
                    WHERE k.video_id = v.id
                      AND k.normalized_keyword ILIKE '%' || :subject || '%'
                )
              )
            """
        ),
        {"user_id": user_id, "subject": subject},
    ).mappings().one()
    return dict(row)


def _duration_phrase(seconds: float) -> str:
    hours = seconds / 3600
    if hours < 0.1:
        return f"{round(seconds / 60)} minutes"
    return f"{hours:.1f} hours"
