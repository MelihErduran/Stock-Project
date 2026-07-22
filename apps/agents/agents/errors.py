"""Errors for live-agent availability (no silent heuristic fallback)."""


class AgentUnavailableError(RuntimeError):
    """Raised when a live LLM agent cannot run and fallback is disabled."""


def refuse_or_fallback(
    *,
    allow_fallback: bool,
    agent_name: str,
    reason: str,
    fallback,
):
    """Return fallback() if allowed, otherwise raise AgentUnavailableError."""
    if allow_fallback:
        return fallback()
    raise AgentUnavailableError(f"{agent_name}: {reason}")
