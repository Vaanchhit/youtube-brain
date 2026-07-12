from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class VideoFeature:
    video_id: str
    title: str
    channel_id: str | None = None
    channel_name: str | None = None
    topics: set[str] = field(default_factory=set)
    entities: set[str] = field(default_factory=set)
    keywords: set[str] = field(default_factory=set)
    embedding_similarity: float = 0.0
    completion_ratio: float = 0.0
    rewatch_count: int = 0


@dataclass(frozen=True)
class RecommendationCandidate:
    video_id: str
    title: str
    score: float
    reason: str
    features: dict[str, float]


def rank_similar_watched(
    source: VideoFeature,
    candidates: list[VideoFeature],
    *,
    limit: int = 10,
) -> list[RecommendationCandidate]:
    ranked: list[RecommendationCandidate] = []
    for candidate in candidates:
        if candidate.video_id == source.video_id:
            continue
        score, features = video_similarity(source, candidate)
        ranked.append(
            RecommendationCandidate(
                video_id=candidate.video_id,
                title=candidate.title,
                score=score,
                reason=_reason(features),
                features=features,
            )
        )
    return sorted(ranked, key=lambda item: item.score, reverse=True)[:limit]


def recommend_unseen_from_patterns(
    watched: list[VideoFeature],
    unseen: list[VideoFeature],
    *,
    limit: int = 10,
) -> list[RecommendationCandidate]:
    profile = _user_profile(watched)
    ranked: list[RecommendationCandidate] = []
    for candidate in unseen:
        topic = _jaccard(profile.topics, candidate.topics)
        entity = _jaccard(profile.entities, candidate.entities)
        keyword = _jaccard(profile.keywords, candidate.keywords)
        creator = 1.0 if candidate.channel_id and candidate.channel_id in profile.channel_ids else 0.0
        score = 0.38 * topic + 0.28 * entity + 0.16 * keyword + 0.12 * creator + 0.06 * candidate.embedding_similarity
        features = {
            "topic_overlap": round(topic, 6),
            "entity_overlap": round(entity, 6),
            "keyword_overlap": round(keyword, 6),
            "creator_affinity": creator,
            "embedding_similarity": candidate.embedding_similarity,
        }
        ranked.append(
            RecommendationCandidate(
                video_id=candidate.video_id,
                title=candidate.title,
                score=round(score, 6),
                reason=_reason(features),
                features=features,
            )
        )
    return sorted(ranked, key=lambda item: item.score, reverse=True)[:limit]


def video_similarity(left: VideoFeature, right: VideoFeature) -> tuple[float, dict[str, float]]:
    topic = _jaccard(left.topics, right.topics)
    entity = _jaccard(left.entities, right.entities)
    keyword = _jaccard(left.keywords, right.keywords)
    creator = 1.0 if left.channel_id and left.channel_id == right.channel_id else 0.0
    score = 0.34 * topic + 0.28 * entity + 0.14 * keyword + 0.12 * creator + 0.12 * right.embedding_similarity
    return round(score, 6), {
        "topic_overlap": round(topic, 6),
        "entity_overlap": round(entity, 6),
        "keyword_overlap": round(keyword, 6),
        "creator_similarity": creator,
        "embedding_similarity": right.embedding_similarity,
    }


@dataclass(frozen=True)
class UserProfile:
    topics: set[str]
    entities: set[str]
    keywords: set[str]
    channel_ids: set[str]


def _user_profile(watched: list[VideoFeature]) -> UserProfile:
    topics: set[str] = set()
    entities: set[str] = set()
    keywords: set[str] = set()
    channel_ids: set[str] = set()
    for video in watched:
        weight = 1 + min(video.rewatch_count, 3)
        if video.completion_ratio < 0.25:
            continue
        topics.update(video.topics)
        entities.update(video.entities)
        keywords.update(list(video.keywords)[: max(weight, 1)])
        if video.channel_id:
            channel_ids.add(video.channel_id)
    return UserProfile(topics=topics, entities=entities, keywords=keywords, channel_ids=channel_ids)


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _reason(features: dict[str, float]) -> str:
    strongest = max(features.items(), key=lambda item: item[1])
    labels = {
        "topic_overlap": "shared topics",
        "entity_overlap": "shared people or companies",
        "keyword_overlap": "shared keywords",
        "creator_similarity": "same creator",
        "creator_affinity": "creator affinity",
        "embedding_similarity": "semantic similarity",
    }
    return labels.get(strongest[0], "similar viewing pattern")
