from app.services.metadata import extract_metadata


def test_extract_metadata_finds_structured_business_and_technical_signals():
    result = extract_metadata(
        "Warren Buffett said NVIDIA has network effects in AI. "
        "Revenue was $2 billion after January 2025. "
        "The team uses Python, PostgreSQL, and React. "
        "I read book The Intelligent Investor."
    )

    assert any(person.normalized == "warren buffett" for person in result.people)
    assert any(company.normalized == "nvidia" for company in result.companies)
    assert any(framework.normalized == "network effects" for framework in result.frameworks)
    assert any(language.normalized == "python" for language in result.programming_languages)
    assert any(technology.normalized == "postgresql" for technology in result.technologies)
    assert any(currency.code == "USD" and currency.amount == 2_000_000_000 for currency in result.currencies)
    assert any(metric.label == "revenue" for metric in result.financial_metrics)
    assert any(date.date_value and date.date_value.year == 2025 for date in result.dates)
    assert any(book.normalized.startswith("the intelligent investor") for book in result.books)


def test_extract_metadata_finds_quotes():
    result = extract_metadata('Naval said "leverage is a force multiplier for judgement" in the interview.')

    assert any("force multiplier" in quote.normalized for quote in result.quotes)


def test_extract_metadata_finds_urls_and_statistics():
    result = extract_metadata("See https://example.com/report. Inflation moved 75 bps and margins hit 42%.")

    assert result.urls[0].domain == "example.com"
    assert any(stat.unit == "bps" and stat.value == 75 for stat in result.statistics)
    assert any(stat.unit == "%" and stat.value == 42 for stat in result.statistics)
