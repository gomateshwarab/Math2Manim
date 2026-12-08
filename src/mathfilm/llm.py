"""One small wrapper around the model API. Change only this file to change provider."""

from __future__ import annotations

import json
import os
import re

DEFAULT_MODEL = os.environ.get("MATHFILM_MODEL", "claude-sonnet-5-5")


class LLMError(RuntimeError):
    pass


def complete(system: str, user: str, model: str = DEFAULT_MODEL) -> str:
    """Send one system + user message. Return the text of the reply."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise LLMError("ANTHROPIC_API_KEY is not set")
    import anthropic

    client = anthropic.Anthropic()
    reply = client.messages.create(
        model=model,
        max_tokens=16_000,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return "".join(block.text for block in reply.content if block.type == "text")


def extract_json(text: str) -> dict:
    """Return the first JSON object in a reply, with or without a ```json fence."""
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    candidate = fenced.group(1) if fenced else text[text.find("{") : text.rfind("}") + 1]
    try:
        value = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise LLMError(f"reply is not JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise LLMError("reply JSON is not an object")
    return value


def extract_python(text: str) -> str:
    """Return the code in the first ```python fence of a reply."""
    match = re.search(r"```python\s*(.*?)```", text, re.DOTALL)
    if not match:
        raise LLMError("reply has no ```python block")
    return match.group(1).strip() + "\n"
