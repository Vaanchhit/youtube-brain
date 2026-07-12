from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

IntentName = Literal["statistics", "recommendation", "synthesis", "search", "hybrid"]
StatisticKind = Literal["watch_time", "video_count", "top_creators"]


@dataclass(frozen=True)
class IntentFilters:
    after: datetime | None = None
    before: datetime | None = None

    def as_dict(self) -> dict[str, str]:
        values: dict[str, str] = {}
        if self.after:
            values["after"] = self.after.isoformat()
        if self.before:
            values["before"] = self.before.isoformat()
        return values


@dataclass(frozen=True)
class IntentClassification:
    intent: IntentName
    question: str
    search_query: str
    confidence: float
    statistic_kind: StatisticKind | None = None
    filters: IntentFilters = field(default_factory=IntentFilters)
    matched_rules: tuple[str, ...] = ()


STATS_RULES: tuple[tuple[StatisticKind, tuple[str, ...]], ...] = (
    (
        "watch_time",
        (
            "how many hours",
            "how much time",
            "spent watching",
            "watch time",
        ),
    ),
    (
        "video_count",
        (
            "how many videos",
            "number of videos",
            "videos have i watched",
        ),
    ),
    (
        "top_creators",
        (
            "which creator",
            "which creators",
            "top creator",
            "top creators",
            "watched most",
        ),
    ),
)

RECOMMENDATION_RULES = (
    "recommend",
    "related",
    "something similar",
    "something related",
    "what should i watch",
    "to watch next",
)

SYNTHESIS_RULES = (
    "summarize",
    "summary",
    "everything i watched",
    "everything i've watched",
    "what have i learned",
    "what did i learn",
)

SEARCH_RULES = (
    "find",
    "show",
    "where",
    "clip",
    "clips mentioning",
    "timestamp",
    "what videos",
)

STOP_PHRASES = (
    "how many hours have i spent watching",
    "how many hours have i watched",
    "how much time have i spent watching",
    "how many videos have i watched about",
    "how many videos have i watched on",
    "which creators discuss",
    "which creator discusses",
    "which creators mention",
    "which creator mentions",
    "which creator have i watched most",
    "which creators have i watched most",
    "summarize everything i've watched about",
    "summarize everything i watched about",
    "what have i learned about",
    "what did i learn about",
    "find the video where",
    "show videos discussing",
    "show me videos discussing",
    "show videos about",
    "what videos discuss",
    "what videos mention",
    "recommend something related to",
    "recommend something similar to",
    "what should i watch about",
)


def classify_intent(question: str) -> IntentClassification:
    normalized = _normalize(question)
    filters = _extract_filters(normalized)
    search_query = _extract_subject(normalized)

    statistic_kind, stats_matches = _match_statistics(normalized)
    if statistic_kind:
        if statistic_kind == "top_creators" and not _has_subject_marker(normalized):
            search_query = ""
        return IntentClassification(
            intent="statistics",
            question=question,
            search_query=search_query,
            statistic_kind=statistic_kind,
            confidence=0.93,
            filters=filters,
            matched_rules=stats_matches,
        )

    recommendation_matches = _matched_terms(normalized, RECOMMENDATION_RULES)
    if recommendation_matches:
        return IntentClassification(
            intent="recommendation",
            question=question,
            search_query=search_query,
            confidence=0.88,
            filters=filters,
            matched_rules=recommendation_matches,
        )

    synthesis_matches = _matched_terms(normalized, SYNTHESIS_RULES)
    if synthesis_matches:
        return IntentClassification(
            intent="synthesis",
            question=question,
            search_query=search_query,
            confidence=0.84,
            filters=filters,
            matched_rules=synthesis_matches,
        )

    search_matches = _matched_terms(normalized, SEARCH_RULES)
    if search_matches:
        return IntentClassification(
            intent="search",
            question=question,
            search_query=search_query,
            confidence=0.78,
            filters=filters,
            matched_rules=search_matches,
        )

    return IntentClassification(
        intent="hybrid",
        question=question,
        search_query=search_query or normalized,
        confidence=0.55,
        filters=filters,
        matched_rules=(),
    )


def _match_statistics(text_value: str) -> tuple[StatisticKind | None, tuple[str, ...]]:
    for statistic_kind, rules in STATS_RULES:
        matches = _matched_terms(text_value, rules)
        if matches:
            return statistic_kind, matches
    return None, ()


def _matched_terms(text_value: str, rules: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(rule for rule in rules if rule in text_value)


def _has_subject_marker(text_value: str) -> bool:
    return any(marker in text_value for marker in (" about ", " discuss", " mention", " on "))


def _normalize(question: str) -> str:
    return re.sub(r"\s+", " ", question.strip().lower().rstrip("?.!"))


def _extract_subject(question: str) -> str:
    subject = question
    for phrase in STOP_PHRASES:
        subject = subject.replace(phrase, " ")
    subject = re.sub(
        r"\b(videos?|watched|watching|watch|about|on|the|my|i|have|has|spent|hours?|many|me|please)\b",
        " ",
        subject,
    )
    subject = re.sub(
        r"\b(after|since|before)\s+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
        r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+20\d{2}\b",
        " ",
        subject,
    )
    return re.sub(r"\s+", " ", subject).strip()


def _extract_filters(text_value: str) -> IntentFilters:
    return IntentFilters(
        after=_extract_month_year(text_value, ("after", "since")),
        before=_extract_month_year(text_value, ("before",)),
    )


def _extract_month_year(text_value: str, prefixes: tuple[str, ...]) -> datetime | None:
    prefix_pattern = "|".join(prefixes)
    match = re.search(
        rf"\b(?:{prefix_pattern})\s+"
        r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
        r"aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+(20\d{2})\b",
        text_value,
    )
    if not match:
        return None
    months = {
        "jan": 1,
        "feb": 2,
        "mar": 3,
        "apr": 4,
        "may": 5,
        "jun": 6,
        "jul": 7,
        "aug": 8,
        "sep": 9,
        "oct": 10,
        "nov": 11,
        "dec": 12,
    }
    month = months[match.group(1)[:3]]
    return datetime(int(match.group(2)), month, 1, tzinfo=UTC)
