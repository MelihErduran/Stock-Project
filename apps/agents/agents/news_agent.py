import json

from agents.fallback import fallback_news_agent
from agents.news_fetcher import NewsArticle
from agents.news_output import NewsAgentOutput


def run_news_agent(
    symbol: str,
    articles: list[NewsArticle],
    *,
    api_key: str | None = None,
    model: str = "gemini-3.5-flash",
    llm_provider: str = "gemini",
) -> NewsAgentOutput:
    if not api_key or not articles:
        return fallback_news_agent(symbol, articles)

    try:
        from agents.llm_runner import run_structured_agent

        payload = json.dumps(
            {"symbol": symbol, "articles": [a.model_dump() for a in articles]}
        )
        return run_structured_agent(
            name="news_agent",
            instruction_path="news_agent.md",
            user_message=payload,
            output_schema=NewsAgentOutput,
            output_key="news_output",
            api_key=api_key,
            model=model,
            llm_provider=llm_provider,
        )
    except Exception:
        return fallback_news_agent(symbol, articles)
