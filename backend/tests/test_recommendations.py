from app.services.recommendations import (
    VideoFeature,
    rank_similar_watched,
    recommend_unseen_from_patterns,
)


def test_rank_similar_watched_prioritizes_topic_and_entity_overlap():
    source = VideoFeature(
        video_id="source",
        title="AI Agents",
        channel_id="c1",
        topics={"ai agents", "startups"},
        entities={"openai", "nvidia"},
        keywords={"agents", "tools"},
    )
    candidates = [
        VideoFeature(video_id="weak", title="Cooking", topics={"food"}, entities={"chef"}),
        VideoFeature(
            video_id="strong",
            title="NVIDIA Agents",
            channel_id="c1",
            topics={"ai agents", "startups"},
            entities={"nvidia"},
            keywords={"agents"},
        ),
    ]

    ranked = rank_similar_watched(source, candidates)

    assert ranked[0].video_id == "strong"
    assert ranked[0].score > ranked[1].score


def test_recommend_unseen_uses_user_profile():
    watched = [
        VideoFeature(
            video_id="w1",
            title="VC",
            channel_id="creator",
            topics={"venture capital"},
            entities={"naval ravikant"},
            keywords={"startups"},
            completion_ratio=0.9,
        )
    ]
    unseen = [
        VideoFeature(video_id="u1", title="Random", topics={"gardening"}),
        VideoFeature(
            video_id="u2",
            title="Startup Investing",
            channel_id="creator",
            topics={"venture capital"},
            entities={"naval ravikant"},
            keywords={"startups"},
        ),
    ]

    ranked = recommend_unseen_from_patterns(watched, unseen)

    assert ranked[0].video_id == "u2"
    assert ranked[0].features["creator_affinity"] == 1.0
