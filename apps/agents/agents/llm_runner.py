from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal, TypeVar

import httpx
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

LlmProvider = Literal["gemini", "grok"]

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
XAI_CHAT_URL = "https://api.x.ai/v1/chat/completions"


def _load_prompt(filename: str) -> str:
    return (PROMPTS_DIR / filename).read_text(encoding="utf-8")


def _prepare_json_schema(schema: dict) -> dict:
    cleaned = json.loads(json.dumps(schema))
    cleaned.pop("title", None)
    return cleaned


def _run_gemini_structured_agent(
    *,
    name: str,
    instruction: str,
    user_message: str,
    output_schema: type[T],
    output_key: str,
    api_key: str,
    model: str,
) -> T:
    os.environ["GOOGLE_API_KEY"] = api_key

    import asyncio

    from google.adk.agents import LlmAgent
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types

    agent = LlmAgent(
        name=name,
        model=model,
        instruction=instruction,
        output_schema=output_schema,
        output_key=output_key,
    )

    async def _run() -> T:
        session_service = InMemorySessionService()
        app_name = "signalos"
        user_id = "system"
        session = await session_service.create_session(
            app_name=app_name,
            user_id=user_id,
        )
        runner = Runner(
            agent=agent,
            app_name=app_name,
            session_service=session_service,
        )
        user_content = types.Content(
            role="user",
            parts=[types.Part(text=user_message)],
        )
        final_text = ""
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session.id,
            new_message=user_content,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                final_text = event.content.parts[0].text or ""

        if final_text.strip():
            return output_schema.model_validate(json.loads(final_text))

        session = await session_service.get_session(
            app_name=app_name,
            user_id=user_id,
            session_id=session.id,
        )
        if session and output_key in session.state:
            state_value = session.state[output_key]
            if isinstance(state_value, output_schema):
                return state_value
            if isinstance(state_value, dict):
                return output_schema.model_validate(state_value)
            if isinstance(state_value, str):
                return output_schema.model_validate(json.loads(state_value))

        raise RuntimeError(f"ADK agent {name} produced no structured output")

    return asyncio.run(_run())


def _run_grok_structured_agent(
    *,
    name: str,
    instruction: str,
    user_message: str,
    output_schema: type[T],
    api_key: str,
    model: str,
) -> T:
    schema = _prepare_json_schema(output_schema.model_json_schema())
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": instruction},
            {"role": "user", "content": user_message},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": name,
                "schema": schema,
                "strict": True,
            },
        },
    }
    response = httpx.post(
        XAI_CHAT_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=120.0,
    )
    response.raise_for_status()
    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError(f"xAI agent {name} returned no choices")
    content = choices[0].get("message", {}).get("content")
    if not content or not str(content).strip():
        raise RuntimeError(f"xAI agent {name} produced no structured output")
    return output_schema.model_validate_json(content)


def run_structured_agent(
    *,
    name: str,
    instruction_path: str,
    user_message: str,
    output_schema: type[T],
    output_key: str,
    api_key: str,
    model: str,
    llm_provider: LlmProvider = "gemini",
) -> T:
    instruction = _load_prompt(instruction_path)
    if llm_provider == "grok":
        return _run_grok_structured_agent(
            name=name,
            instruction=instruction,
            user_message=user_message,
            output_schema=output_schema,
            api_key=api_key,
            model=model,
        )
    return _run_gemini_structured_agent(
        name=name,
        instruction=instruction,
        user_message=user_message,
        output_schema=output_schema,
        output_key=output_key,
        api_key=api_key,
        model=model,
    )
