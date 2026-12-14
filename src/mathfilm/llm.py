"""One small wrapper around the model API. Change only this file to change provider.

Provider: Google Gemini API, through the official `google-genai` SDK.
"""

from __future__ import annotations

import json
import os
import re

DEFAULT_MODEL = os.environ.get("MATHFILM_MODEL", "gemini-3.8-flash")
MAX_OUTPUT_TOKENS = int(os.environ.get("MATHFILM_MAX_OUTPUT_TOKENS", "32768"))
KEY_VARS = ("GEMINI_API_KEY", "GOOGLE_API_KEY")


class LLMError(RuntimeError):
    pass


def api_key() -> str | None:
    """Return the Gemini API key from the environment, or None. Never print it."""
    for var in KEY_VARS:
        value = os.environ.get(var)
        if value:
            return value
    return None


def complete(system: str, user: str, model: str = DEFAULT_MODEL) -> str:
    """Send one system + user message. Return the text of the reply."""
    key = api_key()
    if not key:
        raise LLMError("GEMINI_API_KEY is not set")
    from google import genai
    from google.genai import errors, types

    client = genai.Client(api_key=key)
    try:
        reply = client.models.generate_content(
            model=model,
            contents=user,
            config=types.GenerateContentConfig(
                system_instruction=system,
                max_output_tokens=MAX_OUTPUT_TOKENS,
            ),
        )
    except errors.APIError as exc:
        raise LLMError(f"Gemini API error {exc.code}: {exc.message}") from exc
    finally:
        client.close()

    text = _reply_text(reply)
    if not text:
        raise LLMError(f"Gemini returned no text ({_why_empty(reply)})")
    return text


def _reply_text(reply) -> str:
    """Join the text parts of the first candidate, skipping thought summaries."""
    candidates = getattr(reply, "candidates", None) or []
    if not candidates or not candidates[0].content or not candidates[0].content.parts:
        return ""
    return "".join(
        part.text for part in candidates[0].content.parts
        if getattr(part, "text", None) and not getattr(part, "thought", False)
    )


def _why_empty(reply) -> str:
    feedback = getattr(reply, "prompt_feedback", None)
    if feedback and getattr(feedback, "block_reason", None):
        return f"prompt blocked: {feedback.block_reason}"
    candidates = getattr(reply, "candidates", None) or []
    if candidates and getattr(candidates[0], "finish_reason", None):
        return f"finish reason: {candidates[0].finish_reason}"
    return "no candidates"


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


def extract_code(text: str, *languages: str) -> str:
    """Return the code in the first fence tagged with one of ``languages``."""
    tags = "|".join(re.escape(lang) for lang in languages)
    match = re.search(rf"```(?:{tags})[ \t]*\n(.*?)```", text, re.DOTALL)
    if not match:
        raise LLMError(f"reply has no ```{languages[0]} block")
    return match.group(1).strip() + "\n"


def extract_python(text: str) -> str:
    """Return the code in the first ```python fence of a reply."""
    return extract_code(text, "python")
