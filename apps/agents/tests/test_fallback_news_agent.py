from agents.fallback import fallback_news_agent
from agents.news_fetcher import NewsArticle


def test_fallback_no_articles():
    output = fallback_news_agent("NVDA", [])
    assert output.agent_name == "news_agent"
    assert output.score == 0
    assert output.needs_human_review is True
    assert output.catalyst == "none"
    assert "No recent news" in output.summary


def test_fallback_with_articles_has_sources():
    articles = [
        NewsArticle(
            headline="NVDA shares surge on earnings beat",
            summary="Revenue up",
            url="https://example.com/nvda",
            source="Reuters",
            published_at="2026-07-07T12:00:00+00:00",
        )
    ]
    output = fallback_news_agent("NVDA", articles)
    assert output.score > 0
    assert len(output.sources) == 1
    assert output.sources[0].url == "https://example.com/nvda"
    assert output.catalyst == "earnings"
