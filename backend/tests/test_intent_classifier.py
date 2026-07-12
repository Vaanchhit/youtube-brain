from datetime import UTC, datetime

from app.services.intent_classifier import classify_intent


def test_classify_intent_detects_statistics_subject_and_kind():
    result = classify_intent("How many hours have I spent watching AI agents?")

    assert result.intent == "statistics"
    assert result.statistic_kind == "watch_time"
    assert result.search_query == "ai agents"
    assert result.confidence > 0.9


def test_classify_intent_detects_creator_analytics_without_subject():
    result = classify_intent("Which creator have I watched most?")

    assert result.intent == "statistics"
    assert result.statistic_kind == "top_creators"
    assert result.search_query == ""


def test_classify_intent_detects_synthesis():
    result = classify_intent("Summarize everything I watched about product strategy.")

    assert result.intent == "synthesis"
    assert result.search_query == "product strategy"


def test_classify_intent_extracts_time_filters():
    result = classify_intent("Show videos discussing inflation after January 2025")

    assert result.intent == "search"
    assert result.search_query == "inflation"
    assert result.filters.after == datetime(2025, 1, 1, tzinfo=UTC)
