from datetime import UTC, datetime, timedelta

from app.services.retrieval import (
    RankingWeights,
    RetrievalCandidate,
    build_context,
    detect_intent,
    rank_candidates,
)


def test_rank_candidates_combines_semantic_and_watch_signals():
    now = datetime(2026, 7, 4, tzinfo=UTC)
    candidates = [
        RetrievalCandidate(
            chunk_id="a",
            video_id="v1",
            title="Old weak match",
            channel_name="A",
            text="old",
            start_seconds=10,
            end_seconds=20,
            youtube_video_id="abc123",
            semantic_score=0.7,
            lexical_score=0.1,
            completion_ratio=0.1,
            watched_at=now - timedelta(days=700),
        ),
        RetrievalCandidate(
            chunk_id="b",
            video_id="v2",
            title="Strong watched match",
            channel_name="B",
            text="network effects",
            start_seconds=30,
            end_seconds=40,
            youtube_video_id="def456",
            semantic_score=0.72,
            lexical_score=0.8,
            completion_ratio=0.95,
            rewatch_count=2,
            creator_affinity=0.5,
            liked=True,
            watched_at=now - timedelta(days=5),
        ),
    ]

    ranked = rank_candidates(candidates, weights=RankingWeights(), now=now)

    assert ranked[0].chunk_id == "b"
    assert ranked[0].final_score > ranked[1].final_score
    assert ranked[0].debug["completion"] == 0.95


def test_detect_intent_extracts_time_filter():
    intent = detect_intent("Show videos discussing inflation after January 2025")

    assert intent.name == "search"
    assert intent.filters.after == datetime(2025, 1, 1, tzinfo=UTC)


def test_build_context_includes_exact_timestamp_links():
    context = build_context(
        [
            RetrievalCandidate(
                chunk_id="a",
                video_id="v1",
                title="Network Effects",
                channel_name="Creator",
                text="Liquidity creates network effects.",
                start_seconds=75,
                end_seconds=90,
                youtube_video_id="abc123",
            )
        ]
    )

    assert "1:15" in context
    assert "https://www.youtube.com/watch?v=abc123&t=75s" in context
