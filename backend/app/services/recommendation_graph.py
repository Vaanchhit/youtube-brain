from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import (
    Channel,
    Entity,
    EntityMention,
    Keyword,
    Recommendation,
    Topic,
    TopicScore,
    Video,
    WatchSession,
)
from app.services.recommendations import (
    VideoFeature,
    rank_similar_watched,
    recommend_unseen_from_patterns,
)


def rebuild_recommendations_for_user(
    db: Session,
    *,
    user_id: str,
    source_video_id: str | None = None,
) -> None:
    user_uuid = uuid.UUID(user_id)
    watched_ids = _watched_video_ids(db, user_uuid)
    if not watched_ids:
        return

    features = _video_features(db, list(watched_ids))
    watched_features = [feature for feature in features if uuid.UUID(feature.video_id) in watched_ids]

    if source_video_id:
        source = next((item for item in watched_features if item.video_id == source_video_id), None)
        if source:
            db.execute(
                delete(Recommendation).where(
                    Recommendation.user_id == user_uuid,
                    Recommendation.category == "watched_similar",
                    Recommendation.source_video_id == uuid.UUID(source_video_id),
                )
            )
            for item in rank_similar_watched(source, watched_features, limit=12):
                db.add(
                    Recommendation(
                        user_id=user_uuid,
                        source_video_id=uuid.UUID(source_video_id),
                        recommended_video_id=uuid.UUID(item.video_id),
                        category="watched_similar",
                        reason=item.reason,
                        score=item.score,
                        features=item.features,
                    )
                )

    unseen_ids = _unseen_catalog_video_ids(db, user_uuid)
    db.execute(
        delete(Recommendation).where(
            Recommendation.user_id == user_uuid,
            Recommendation.category == "unseen",
        )
    )
    if unseen_ids:
        unseen_features = _video_features(db, list(unseen_ids))
        for item in recommend_unseen_from_patterns(watched_features, unseen_features, limit=20):
            db.add(
                Recommendation(
                    user_id=user_uuid,
                    recommended_video_id=uuid.UUID(item.video_id),
                    category="unseen",
                    reason=item.reason,
                    score=item.score,
                    features=item.features,
                )
            )


def _watched_video_ids(db: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    return {
        row[0]
        for row in db.execute(
            select(WatchSession.video_id).where(WatchSession.user_id == user_id).distinct()
        ).tuples()
    }


def _unseen_catalog_video_ids(db: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    watched = select(WatchSession.video_id).where(WatchSession.user_id == user_id)
    return {
        row[0]
        for row in db.execute(select(Video.id).where(Video.id.not_in(watched))).tuples()
    }


def _video_features(db: Session, video_ids: list[uuid.UUID]) -> list[VideoFeature]:
    if not video_ids:
        return []

    topic_map = _topic_map(db, video_ids)
    entity_map = _entity_map(db, video_ids)
    keyword_map = _keyword_map(db, video_ids)
    watch_map = _watch_map(db, video_ids)

    rows = (
        db.execute(
            select(Video.id, Video.title, Video.channel_id, Channel.name)
            .outerjoin(Channel, Channel.id == Video.channel_id)
            .where(Video.id.in_(video_ids))
        )
        .tuples()
        .all()
    )

    features: list[VideoFeature] = []
    for video_id, title, channel_id, channel_name in rows:
        watch = watch_map.get(video_id, {})
        features.append(
            VideoFeature(
                video_id=str(video_id),
                title=title,
                channel_id=str(channel_id) if channel_id else None,
                channel_name=channel_name,
                topics=topic_map[video_id],
                entities=entity_map[video_id],
                keywords=keyword_map[video_id],
                completion_ratio=float(watch.get("completion_ratio", 0)),
                rewatch_count=int(watch.get("rewatch_count", 0)),
            )
        )
    return features


def _topic_map(db: Session, video_ids: list[uuid.UUID]) -> defaultdict[uuid.UUID, set[str]]:
    mapping: defaultdict[uuid.UUID, set[str]] = defaultdict(set)
    rows = (
        db.execute(
            select(TopicScore.video_id, Topic.slug)
            .join(Topic, Topic.id == TopicScore.topic_id)
            .where(TopicScore.video_id.in_(video_ids))
        )
        .tuples()
        .all()
    )
    for video_id, slug in rows:
        mapping[video_id].add(slug)
    return mapping


def _entity_map(db: Session, video_ids: list[uuid.UUID]) -> defaultdict[uuid.UUID, set[str]]:
    mapping: defaultdict[uuid.UUID, set[str]] = defaultdict(set)
    rows = (
        db.execute(
            select(EntityMention.video_id, Entity.normalized_name)
            .join(Entity, Entity.id == EntityMention.entity_id)
            .where(EntityMention.video_id.in_(video_ids))
        )
        .tuples()
        .all()
    )
    for video_id, normalized_name in rows:
        mapping[video_id].add(normalized_name)
    return mapping


def _keyword_map(db: Session, video_ids: list[uuid.UUID]) -> defaultdict[uuid.UUID, set[str]]:
    mapping: defaultdict[uuid.UUID, set[str]] = defaultdict(set)
    rows = (
        db.execute(
            select(Keyword.video_id, Keyword.normalized_keyword)
            .where(Keyword.video_id.in_(video_ids))
            .order_by(Keyword.score.desc())
        )
        .tuples()
        .all()
    )
    for video_id, keyword in rows:
        if len(mapping[video_id]) < 40:
            mapping[video_id].add(keyword)
    return mapping


def _watch_map(db: Session, video_ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, float]]:
    rows = (
        db.execute(
            select(
                WatchSession.video_id,
                func.max(WatchSession.completion_ratio),
                func.max(WatchSession.rewatch_count),
            )
            .where(WatchSession.video_id.in_(video_ids))
            .group_by(WatchSession.video_id)
        )
        .tuples()
        .all()
    )
    return {
        video_id: {"completion_ratio": completion_ratio or 0, "rewatch_count": rewatch_count or 0}
        for video_id, completion_ratio, rewatch_count in rows
    }
