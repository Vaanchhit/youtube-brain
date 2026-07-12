from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import urlparse

URL_RE = re.compile(r"https?://[^\s)>\]]+", re.I)
MONTH_RE = re.compile(
    r"\b(?P<month>Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
    r"\s+(?:(?P<day>\d{1,2}),?\s+)?(?P<year>20\d{2}|19\d{2})\b",
    re.I,
)
CURRENCY_AMOUNT_RE = re.compile(
    r"(?P<symbol>[$€£₹])\s?(?P<amount>\d+(?:\.\d+)?)\s?"
    r"(?P<scale>trillion|billion|million|thousand|tn|bn|m|k)?",
    re.I,
)
PERCENT_RE = re.compile(r"\b(?P<value>\d+(?:\.\d+)?)\s?(?P<unit>%|percent|bps|x)(?!\w)", re.I)
BOOK_RE = re.compile(
    r"\b(?:book|read|reading|called|titled)\s+[\"']?(?P<title>[A-Z][A-Za-z0-9:,' -]{2,90})[\"']?",
)
TITLE_BY_AUTHOR_RE = re.compile(
    r"[\"'](?P<title>[A-Z][A-Za-z0-9:,' -]{2,90})[\"']\s+by\s+(?P<author>[A-Z][A-Za-z .'-]{2,60})"
)
CAPITALIZED_PHRASE_RE = re.compile(r"\b(?:[A-Z][A-Za-z0-9&.'-]+(?:\s+|$)){2,5}")
QUOTE_RE = re.compile(r"[\"“](?P<quote>[^\"”]{12,240})[\"”]")

STOPWORDS = {
    "about",
    "after",
    "again",
    "also",
    "because",
    "between",
    "could",
    "every",
    "from",
    "have",
    "into",
    "just",
    "like",
    "more",
    "much",
    "that",
    "their",
    "there",
    "these",
    "thing",
    "this",
    "through",
    "when",
    "where",
    "which",
    "with",
    "would",
    "your",
}

MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

PROGRAMMING_LANGUAGES = {
    "python",
    "typescript",
    "javascript",
    "rust",
    "go",
    "golang",
    "java",
    "c++",
    "c#",
    "sql",
    "swift",
    "kotlin",
    "ruby",
}

TECHNOLOGIES = {
    "ai",
    "artificial intelligence",
    "machine learning",
    "llm",
    "rag",
    "postgresql",
    "pgvector",
    "redis",
    "kubernetes",
    "docker",
    "react",
    "fastapi",
    "chrome extension",
    "neural network",
    "transformer",
    "gpu",
}

FRAMEWORKS = {
    "network effects",
    "jobs to be done",
    "porter's five forces",
    "first principles",
    "flywheel",
    "moat",
    "zero to one",
    "crossing the chasm",
    "diffusion of innovation",
}

KNOWN_COMPANIES = {
    "nvidia",
    "openai",
    "google",
    "alphabet",
    "microsoft",
    "amazon",
    "meta",
    "apple",
    "tesla",
    "netflix",
    "berkshire hathaway",
    "youtube",
}

KNOWN_PRODUCTS = {
    "chatgpt",
    "gemini",
    "claude",
    "copilot",
    "cuda",
    "iphone",
    "android",
    "aws",
    "azure",
    "google cloud",
    "notion",
    "figma",
    "cursor",
}

KNOWN_PEOPLE = {
    "warren buffett",
    "naval ravikant",
    "elon musk",
    "sam altman",
    "satya nadella",
    "jensen huang",
    "ben thompson",
}

KNOWN_LOCATIONS = {
    "united states",
    "india",
    "china",
    "san francisco",
    "silicon valley",
    "new york",
    "london",
}

CURRENCY_SYMBOLS = {
    "$": ("USD", "US dollar"),
    "€": ("EUR", "Euro"),
    "£": ("GBP", "British pound"),
    "₹": ("INR", "Indian rupee"),
}


@dataclass(frozen=True)
class TextMention:
    text: str
    normalized: str
    start_char: int
    end_char: int
    confidence: float = 1.0


@dataclass(frozen=True)
class EntityCandidate(TextMention):
    entity_type: str = "MISC"


@dataclass(frozen=True)
class UrlCandidate(TextMention):
    domain: str = ""


@dataclass(frozen=True)
class BookCandidate(TextMention):
    author: str | None = None


@dataclass(frozen=True)
class CurrencyCandidate(TextMention):
    code: str | None = None
    amount: float | None = None


@dataclass(frozen=True)
class NumericCandidate(TextMention):
    value: float | None = None
    unit: str | None = None
    label: str | None = None


@dataclass(frozen=True)
class DateCandidate(TextMention):
    date_value: date | None = None


@dataclass
class ExtractionResult:
    entities: list[EntityCandidate] = field(default_factory=list)
    topics: list[TextMention] = field(default_factory=list)
    keywords: list[TextMention] = field(default_factory=list)
    quotes: list[TextMention] = field(default_factory=list)
    urls: list[UrlCandidate] = field(default_factory=list)
    books: list[BookCandidate] = field(default_factory=list)
    frameworks: list[TextMention] = field(default_factory=list)
    companies: list[EntityCandidate] = field(default_factory=list)
    products: list[TextMention] = field(default_factory=list)
    technologies: list[TextMention] = field(default_factory=list)
    programming_languages: list[TextMention] = field(default_factory=list)
    financial_metrics: list[NumericCandidate] = field(default_factory=list)
    currencies: list[CurrencyCandidate] = field(default_factory=list)
    dates: list[DateCandidate] = field(default_factory=list)
    locations: list[TextMention] = field(default_factory=list)
    people: list[EntityCandidate] = field(default_factory=list)
    organizations: list[EntityCandidate] = field(default_factory=list)
    statistics: list[NumericCandidate] = field(default_factory=list)


def extract_metadata(text: str, *, keyword_limit: int = 12) -> ExtractionResult:
    result = ExtractionResult()
    result.urls = _extract_urls(text)
    result.dates = _extract_dates(text)
    result.currencies = _extract_currencies(text)
    result.statistics = _extract_statistics(text)
    result.financial_metrics = _extract_financial_metrics(text)
    result.quotes = _extract_quotes(text)
    result.books = _extract_books(text)
    result.frameworks = _dictionary_mentions(text, FRAMEWORKS)
    result.technologies = _dictionary_mentions(text, TECHNOLOGIES)
    result.programming_languages = _dictionary_mentions(text, PROGRAMMING_LANGUAGES)
    result.products = _dictionary_mentions(text, KNOWN_PRODUCTS)
    result.locations = _dictionary_mentions(text, KNOWN_LOCATIONS)
    result.companies = [
        EntityCandidate(
            text=item.text,
            normalized=item.normalized,
            start_char=item.start_char,
            end_char=item.end_char,
            confidence=item.confidence,
            entity_type="ORG",
        )
        for item in _dictionary_mentions(text, KNOWN_COMPANIES)
    ]
    result.people = [
        EntityCandidate(
            text=item.text,
            normalized=item.normalized,
            start_char=item.start_char,
            end_char=item.end_char,
            confidence=item.confidence,
            entity_type="PERSON",
        )
        for item in _dictionary_mentions(text, KNOWN_PEOPLE)
    ]
    result.organizations = result.companies[:]
    result.entities = _merge_entities(result.people + result.organizations + _extract_capitalized_entities(text))
    result.keywords = _extract_keywords(text, limit=keyword_limit)
    result.topics = _topic_candidates(result.keywords, result.frameworks, result.technologies)
    return result


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def _extract_urls(text: str) -> list[UrlCandidate]:
    urls: list[UrlCandidate] = []
    for match in URL_RE.finditer(text):
        url = match.group(0).rstrip(".,")
        domain = urlparse(url).netloc.lower()
        urls.append(
            UrlCandidate(
                text=url,
                normalized=url.lower(),
                start_char=match.start(),
                end_char=match.start() + len(url),
                domain=domain,
            )
        )
    return urls


def _extract_dates(text: str) -> list[DateCandidate]:
    dates: list[DateCandidate] = []
    for match in MONTH_RE.finditer(text):
        month = MONTHS[match.group("month").lower()[:3]]
        day = int(match.group("day") or 1)
        year = int(match.group("year"))
        date_value: date | None
        try:
            date_value = date(year, month, day)
        except ValueError:
            date_value = None
        dates.append(
            DateCandidate(
                text=match.group(0),
                normalized=normalize_text(match.group(0)),
                start_char=match.start(),
                end_char=match.end(),
                date_value=date_value,
            )
        )
    return dates


def _extract_currencies(text: str) -> list[CurrencyCandidate]:
    currencies: list[CurrencyCandidate] = []
    for match in CURRENCY_AMOUNT_RE.finditer(text):
        symbol = match.group("symbol")
        code, _name = CURRENCY_SYMBOLS[symbol]
        amount = float(match.group("amount"))
        scale = (match.group("scale") or "").lower()
        amount = _apply_scale(amount, scale)
        currencies.append(
            CurrencyCandidate(
                text=match.group(0),
                normalized=normalize_text(match.group(0)),
                start_char=match.start(),
                end_char=match.end(),
                code=code,
                amount=amount,
            )
        )
    return currencies


def _extract_statistics(text: str) -> list[NumericCandidate]:
    stats: list[NumericCandidate] = []
    for match in PERCENT_RE.finditer(text):
        stats.append(
            NumericCandidate(
                text=match.group(0),
                normalized=normalize_text(match.group(0)),
                start_char=match.start(),
                end_char=match.end(),
                value=float(match.group("value")),
                unit=match.group("unit").lower(),
            )
        )
    return stats


def _extract_financial_metrics(text: str) -> list[NumericCandidate]:
    metrics: list[NumericCandidate] = []
    terms = r"revenue|ebitda|arr|valuation|market cap|inflation|interest rate|gross margin|net margin"
    pattern = re.compile(
        rf"\b(?P<label>{terms})\b[^\n.!?]{{0,48}}?(?P<number>[$€£₹]?\s?\d+(?:\.\d+)?\s?(?:%|percent|bps|x|m|bn|million|billion)?)",
        re.I,
    )
    for match in pattern.finditer(text):
        number_match = re.search(r"\d+(?:\.\d+)?", match.group("number"))
        value = float(number_match.group(0)) if number_match else None
        metrics.append(
            NumericCandidate(
                text=match.group(0),
                normalized=normalize_text(match.group(0)),
                start_char=match.start(),
                end_char=match.end(),
                value=value,
                unit=_infer_unit(match.group("number")),
                label=normalize_text(match.group("label")),
            )
        )
    return metrics


def _extract_books(text: str) -> list[BookCandidate]:
    books: list[BookCandidate] = []
    for match in TITLE_BY_AUTHOR_RE.finditer(text):
        title = match.group("title").strip()
        books.append(
            BookCandidate(
                text=title,
                normalized=normalize_text(title),
                start_char=match.start("title"),
                end_char=match.end("title"),
                author=match.group("author").strip(),
                confidence=0.95,
            )
        )
    for match in BOOK_RE.finditer(text):
        title = match.group("title").strip(" '\".,")
        if len(title.split()) > 8:
            title = " ".join(title.split()[:8])
        books.append(
            BookCandidate(
                text=title,
                normalized=normalize_text(title),
                start_char=match.start("title"),
                end_char=match.start("title") + len(title),
                confidence=0.72,
            )
        )
    return _dedupe_mentions(books)


def _extract_quotes(text: str) -> list[TextMention]:
    quotes: list[TextMention] = []
    for match in QUOTE_RE.finditer(text):
        quote = match.group("quote").strip()
        quotes.append(
            TextMention(
                text=quote,
                normalized=normalize_text(quote),
                start_char=match.start("quote"),
                end_char=match.end("quote"),
                confidence=0.8,
            )
        )
    return _dedupe_mentions(quotes)


def _dictionary_mentions(text: str, vocabulary: set[str]) -> list[TextMention]:
    mentions: list[TextMention] = []
    for term in sorted(vocabulary, key=len, reverse=True):
        pattern = re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.I)
        for match in pattern.finditer(text):
            mentions.append(
                TextMention(
                    text=match.group(0),
                    normalized=normalize_text(term),
                    start_char=match.start(),
                    end_char=match.end(),
                    confidence=0.9,
                )
            )
    return _dedupe_mentions(mentions)


def _extract_capitalized_entities(text: str) -> list[EntityCandidate]:
    entities: list[EntityCandidate] = []
    for match in CAPITALIZED_PHRASE_RE.finditer(text):
        phrase = match.group(0).strip()
        if len(phrase) < 4 or phrase.lower() in STOPWORDS:
            continue
        entities.append(
            EntityCandidate(
                text=phrase,
                normalized=normalize_text(phrase),
                start_char=match.start(),
                end_char=match.start() + len(phrase),
                confidence=0.45,
                entity_type="MISC",
            )
        )
    return entities


def _extract_keywords(text: str, *, limit: int) -> list[TextMention]:
    words = [
        normalize_text(word)
        for word in re.findall(r"[A-Za-z][A-Za-z0-9+-]{2,}", text)
        if normalize_text(word) not in STOPWORDS
    ]
    counts = Counter(words)
    mentions: list[TextMention] = []
    for word, count in counts.most_common(limit):
        match = re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, flags=re.I)
        if not match:
            continue
        mentions.append(
            TextMention(
                text=match.group(0),
                normalized=word,
                start_char=match.start(),
                end_char=match.end(),
                confidence=min(1.0, 0.4 + count / 10),
            )
        )
    return mentions


def _topic_candidates(
    keywords: list[TextMention],
    frameworks: list[TextMention],
    technologies: list[TextMention],
) -> list[TextMention]:
    topics = frameworks + technologies + keywords[:6]
    return _dedupe_mentions(topics)


def _merge_entities(entities: list[EntityCandidate]) -> list[EntityCandidate]:
    seen: set[tuple[str, str]] = set()
    merged: list[EntityCandidate] = []
    for entity in sorted(entities, key=lambda item: item.confidence, reverse=True):
        key = (entity.normalized, entity.entity_type)
        if key in seen:
            continue
        seen.add(key)
        merged.append(entity)
    return sorted(merged, key=lambda item: item.start_char)


def _dedupe_mentions[T: TextMention](mentions: list[T]) -> list[T]:
    seen: set[tuple[str, int, int]] = set()
    deduped: list[T] = []
    for mention in mentions:
        key = (mention.normalized, mention.start_char, mention.end_char)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(mention)
    return sorted(deduped, key=lambda item: item.start_char)


def _apply_scale(amount: float, scale: str) -> float:
    if scale in {"trillion", "tn"}:
        return amount * 1_000_000_000_000
    if scale in {"billion", "bn"}:
        return amount * 1_000_000_000
    if scale in {"million", "m"}:
        return amount * 1_000_000
    if scale in {"thousand", "k"}:
        return amount * 1_000
    return amount


def _infer_unit(text: str) -> str | None:
    lowered = text.lower()
    if "%" in lowered or "percent" in lowered:
        return "percent"
    if "bps" in lowered:
        return "bps"
    if "x" in lowered:
        return "multiple"
    if "$" in lowered:
        return "USD"
    if "₹" in lowered:
        return "INR"
    if "€" in lowered:
        return "EUR"
    if "£" in lowered:
        return "GBP"
    return None
