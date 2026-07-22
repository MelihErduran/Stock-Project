import json

from agents.errors import refuse_or_fallback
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
    allow_fallback: bool = True,
) -> NewsAgentOutput:
    if not api_key:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="news_agent",
            reason="LLM API key not configured",
            fallback=lambda: fallback_news_agent(symbol, articles),
        )
    if not articles:
        # No articles to analyze — deterministic empty brief, not an LLM fallback.
        return fallback_news_agent(symbol, articles)

    try:
        from agents.llm_runner import run_structured_agent

        payload = json.dumps(
            {"symbol": symbol, "articles": [a.model_dump(mode="json") for a in articles]}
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
    except Exception as exc:
        return refuse_or_fallback(
            allow_fallback=allow_fallback,
            agent_name="news_agent",
            reason=f"LLM call failed: {exc}",
            fallback=lambda: fallback_news_agent(symbol, articles),
        )
