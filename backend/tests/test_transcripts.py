from app.services.transcripts import (
    TranscriptSegment,
    chunk_transcript,
    clean_transcript_text,
    parse_youtube_transcript,
    split_sentences,
)


def test_parse_youtube_transcript_normalizes_text_and_timestamps():
    segments = parse_youtube_transcript(
        [
            {"text": "Hello&nbsp;world. [Music]", "start": 1.23456, "duration": 2.5},
            {"text": "Network effects matter.", "start": 3.8, "duration": 1.2},
        ]
    )

    assert segments[0].text == "Hello world."
    assert segments[0].start_seconds == 1.235
    assert segments[1].end_seconds == 5.0


def test_chunk_transcript_preserves_sentence_boundaries_and_timestamp_ranges():
    segments = [
        TranscriptSegment("Network effects make marketplaces stronger.", 0, 4),
        TranscriptSegment("The key is liquidity on both sides.", 4, 8),
        TranscriptSegment("Venture capital rewards these compounding loops.", 8, 12),
        TranscriptSegment("But weak retention can break the loop.", 12, 16),
    ]

    chunks = chunk_transcript(segments, target_tokens=12, overlap_tokens=4)

    assert len(chunks) >= 2
    assert chunks[0].text.endswith(".")
    assert chunks[0].start_seconds == 0
    assert chunks[0].end_seconds <= chunks[1].end_seconds
    assert all(chunk.token_count <= 16 for chunk in chunks)


def test_split_sentences_maps_times_from_underlying_segments():
    sentences = split_sentences(
        [
            TranscriptSegment("First idea. Second idea", 10, 14),
            TranscriptSegment("continues here. Third idea.", 14, 18),
        ]
    )

    assert [sentence.text for sentence in sentences] == [
        "First idea.",
        "Second idea continues here.",
        "Third idea.",
    ]
    assert sentences[1].start_seconds == 10
    assert sentences[1].end_seconds == 18


def test_clean_transcript_text_removes_caption_noise():
    assert clean_transcript_text("A  <b>founder</b> [Applause]\n\nspeaks") == "A founder speaks"
