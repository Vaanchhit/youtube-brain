from __future__ import annotations

import html
import re
from collections.abc import Iterable
from dataclasses import dataclass

WHITESPACE_RE = re.compile(r"\s+")
SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])")
TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)


@dataclass(frozen=True)
class TranscriptSegment:
    text: str
    start_seconds: float
    end_seconds: float


@dataclass(frozen=True)
class SentenceSpan:
    text: str
    start_seconds: float
    end_seconds: float
    start_char: int
    end_char: int


@dataclass(frozen=True)
class TranscriptChunk:
    chunk_index: int
    text: str
    start_seconds: float
    end_seconds: float
    token_count: int


def clean_transcript_text(text: str) -> str:
    """Normalize transcript text while preserving words that users might search for."""
    decoded = html.unescape(text)
    decoded = decoded.replace("\u00a0", " ")
    decoded = re.sub(r"\[(music|applause|laughter|silence)\]", " ", decoded, flags=re.I)
    decoded = re.sub(r"<[^>]+>", " ", decoded)
    return WHITESPACE_RE.sub(" ", decoded).strip()


def estimate_tokens(text: str) -> int:
    return len(TOKEN_RE.findall(text))


def parse_youtube_transcript(items: Iterable[dict]) -> list[TranscriptSegment]:
    segments: list[TranscriptSegment] = []
    for item in items:
        raw_text = str(item.get("text") or "")
        text = clean_transcript_text(raw_text)
        if not text:
            continue
        start = max(float(item.get("start") or 0), 0)
        duration = max(float(item.get("duration") or 0), 0)
        segments.append(TranscriptSegment(text=text, start_seconds=start, end_seconds=start + duration))
    return normalize_segments(segments)


def normalize_segments(segments: Iterable[TranscriptSegment]) -> list[TranscriptSegment]:
    normalized: list[TranscriptSegment] = []
    previous_end = 0.0
    for segment in sorted(segments, key=lambda item: item.start_seconds):
        start = max(segment.start_seconds, 0)
        end = max(segment.end_seconds, start)
        if start < previous_end and end <= previous_end:
            start = previous_end
            end = previous_end
        normalized.append(
            TranscriptSegment(
                text=clean_transcript_text(segment.text),
                start_seconds=round(start, 3),
                end_seconds=round(end, 3),
            )
        )
        previous_end = max(previous_end, end)
    return [segment for segment in normalized if segment.text]


def split_sentences(segments: list[TranscriptSegment]) -> list[SentenceSpan]:
    if not segments:
        return []

    text_parts: list[str] = []
    char_timeline: list[tuple[int, int, float, float]] = []
    cursor = 0

    for segment in segments:
        if text_parts:
            text_parts.append(" ")
            cursor += 1
        start_char = cursor
        text_parts.append(segment.text)
        cursor += len(segment.text)
        char_timeline.append((start_char, cursor, segment.start_seconds, segment.end_seconds))

    full_text = "".join(text_parts)
    boundaries = _sentence_boundaries(full_text)

    sentences: list[SentenceSpan] = []
    for start_char, end_char in boundaries:
        sentence_text = full_text[start_char:end_char].strip()
        if not sentence_text:
            continue
        start_seconds, end_seconds = _time_for_span(char_timeline, start_char, end_char)
        sentences.append(
            SentenceSpan(
                text=sentence_text,
                start_seconds=start_seconds,
                end_seconds=end_seconds,
                start_char=start_char,
                end_char=end_char,
            )
        )
    return sentences


def chunk_transcript(
    segments: list[TranscriptSegment],
    *,
    target_tokens: int = 420,
    overlap_tokens: int = 64,
) -> list[TranscriptChunk]:
    if target_tokens <= 0:
        raise ValueError("target_tokens must be positive")
    if overlap_tokens < 0:
        raise ValueError("overlap_tokens cannot be negative")
    if overlap_tokens >= target_tokens:
        raise ValueError("overlap_tokens must be smaller than target_tokens")

    sentences = split_sentences(segments)
    if not sentences:
        return []

    chunks: list[TranscriptChunk] = []
    current: list[SentenceSpan] = []
    current_tokens = 0

    for sentence in sentences:
        sentence_tokens = estimate_tokens(sentence.text)
        if current and current_tokens + sentence_tokens > target_tokens:
            chunks.append(_make_chunk(len(chunks), current))
            current = _overlap_tail(current, overlap_tokens)
            current_tokens = sum(estimate_tokens(item.text) for item in current)

        current.append(sentence)
        current_tokens += sentence_tokens

    if current:
        chunks.append(_make_chunk(len(chunks), current))

    return chunks


def _sentence_boundaries(text: str) -> list[tuple[int, int]]:
    parts: list[tuple[int, int]] = []
    start = 0
    for match in SENTENCE_END_RE.finditer(text):
        end = match.start()
        if end > start:
            parts.append((start, end))
        start = match.end()
    if start < len(text):
        parts.append((start, len(text)))
    return parts or [(0, len(text))]


def _time_for_span(
    timeline: list[tuple[int, int, float, float]], start_char: int, end_char: int
) -> tuple[float, float]:
    overlapping = [
        (seg_start, seg_end)
        for char_start, char_end, seg_start, seg_end in timeline
        if char_start < end_char and char_end > start_char
    ]
    if not overlapping:
        return 0.0, 0.0
    return round(min(start for start, _ in overlapping), 3), round(max(end for _, end in overlapping), 3)


def _overlap_tail(sentences: list[SentenceSpan], overlap_tokens: int) -> list[SentenceSpan]:
    if overlap_tokens == 0:
        return []
    tail: list[SentenceSpan] = []
    token_total = 0
    for sentence in reversed(sentences):
        sentence_tokens = estimate_tokens(sentence.text)
        if tail and token_total + sentence_tokens > overlap_tokens:
            break
        tail.append(sentence)
        token_total += sentence_tokens
    return list(reversed(tail))


def _make_chunk(index: int, sentences: list[SentenceSpan]) -> TranscriptChunk:
    text = clean_transcript_text(" ".join(sentence.text for sentence in sentences))
    return TranscriptChunk(
        chunk_index=index,
        text=text,
        start_seconds=round(min(sentence.start_seconds for sentence in sentences), 3),
        end_seconds=round(max(sentence.end_seconds for sentence in sentences), 3),
        token_count=estimate_tokens(text),
    )
