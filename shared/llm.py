"""ASI:One LLM client shared by every team. The only shared module that touches the network.

ASI:One is OpenAI-compatible: POST https://api.asi1.ai/v1/chat/completions with a Bearer
key, structured output via response_format json_schema (docs.asi1.ai, checked 2026-12-12).

Settings (from .env): ASI1_API_KEY (no key -> callers use their fixture fallback),
ASI1_MODEL (default asi1-mini, the cheapest; "asi1" is the docs' general default).

Teams keep prompts, schemas and parsing in their pure core.py and call:
- `settings()` to get (api_key, model),
- `chat_json()` for one schema-constrained completion,
- `ask_json()` to run a parse-and-retry loop over any `complete` function (tests pass a
  fake one, so they never reach the network).
"""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from dotenv import load_dotenv

API_URL = "https://api.asi1.ai/v1/chat/completions"
DEFAULT_MODEL = "asi1-mini"
TIMEOUT_S = 60
ATTEMPTS = 2  # retry once if the reply doesn't parse

log = logging.getLogger(__name__)

Messages = list[dict[str, str]]
Complete = Callable[[Messages], str]


class LLMError(RuntimeError):
    """The LLM could not produce a usable reply (HTTP error, timeout, or bad replies)."""


def settings() -> tuple[str, str]:
    """(api_key, model). api_key is "" when not configured."""
    load_dotenv()
    key = os.environ.get("ASI1_API_KEY", "").strip()
    model = os.environ.get("ASI1_MODEL", "").strip() or DEFAULT_MODEL
    return key, model


def chat_json(
    messages: Messages,
    schema: dict[str, Any],
    *,
    name: str,
    api_key: str,
    model: str,
    timeout: float = TIMEOUT_S,
) -> str:
    """One chat completion constrained to `schema` (strict); returns the message content."""
    body = {
        "model": model,
        "messages": messages,
        "temperature": 0.2,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": name, "strict": True, "schema": schema},
        },
    }
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode(),
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "circuit-design-agent/0.1",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:300]
        raise LLMError(f"ASI:One returned HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise LLMError(f"could not reach ASI:One: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise LLMError(f"ASI:One returned non-JSON: {exc}") from exc
    try:
        return payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"unexpected ASI:One response shape: {str(payload)[:300]}") from exc


def ask_json[T](
    messages: Messages,
    complete: Complete,
    parse: Callable[[str], T],
    *,
    attempts: int = ATTEMPTS,
    what: str = "reply",
) -> T:
    """Call `complete` and `parse` the reply; on a ValueError, retry with the error fed back.

    A retry sends the rejected reply (as the assistant turn) plus what was wrong with it,
    so the model can correct itself instead of repeating the same mistake.
    Raises LLMError after `attempts` unusable replies.
    """
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        text = complete(messages)
        try:
            return parse(text)
        except ValueError as exc:
            last_error = exc
            log.warning("%s %d/%d unusable: %s", what, attempt, attempts, exc)
            fix = f"That reply was rejected: {exc}. Reply again with corrected JSON only."
            messages = [
                *messages,
                {"role": "assistant", "content": text},
                {"role": "user", "content": fix},
            ]
    raise LLMError(f"no valid {what} after {attempts} attempts: {last_error}")
