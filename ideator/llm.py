"""Ideator LLM calls (ASI:One). The only ideator module that touches the network.

Same endpoint and settings as questioner/llm.py: ASI1_API_KEY (no key -> fixture
fallback), ASI1_MODEL (default asi1-mini).

TODO: `chat_json` is a copy of questioner.llm.chat_json (with a schema name parameter);
move both to shared/llm.py in a shared-only PR.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from dotenv import load_dotenv

from ideator import core
from library.schema import Module, load_all
from shared.schemas import Issue, ProjectState

API_URL = "https://api.asi1.ai/v1/chat/completions"
DEFAULT_MODEL = "asi1-mini"
TIMEOUT_S = 60
ATTEMPTS = 2  # retry once if the reply doesn't parse

log = logging.getLogger(__name__)

Complete = Callable[[list[dict[str, str]]], str]


class LLMError(RuntimeError):
    """The LLM could not produce usable part choices (HTTP error, timeout, or bad replies)."""


def settings() -> tuple[str, str]:
    """(api_key, model). api_key is "" when not configured."""
    load_dotenv()
    key = os.environ.get("ASI1_API_KEY", "").strip()
    model = os.environ.get("ASI1_MODEL", "").strip() or DEFAULT_MODEL
    return key, model


def chat_json(
    messages: list[dict[str, str]],
    schema: dict[str, Any],
    *,
    name: str,
    api_key: str,
    model: str,
    timeout: float = TIMEOUT_S,
) -> str:
    """One chat completion constrained to `schema`; returns the message content."""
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
    try:
        return payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"unexpected ASI:One response shape: {str(payload)[:300]}") from exc


def run(
    state: ProjectState,
    feedback: list[Issue],
    *,
    complete: Complete | None = None,
    modules: Mapping[str, Module] | None = None,
) -> dict[str, Any]:
    """Ideator stage: LLM-picked parts from the library, or the fixture when no API key is set.

    `complete` lets tests inject a fake LLM; `modules` overrides the parts library.
    """
    if modules is None:
        modules = load_all()
    if complete is None:
        api_key, model = settings()
        if not api_key:
            return core.run(state, feedback)
        schema = core.ideas_schema(list(modules))

        def complete(messages: list[dict[str, str]]) -> str:
            return chat_json(messages, schema, name="ideas", api_key=api_key, model=model)

    messages = core.build_messages(state, feedback, modules)
    last_error: Exception | None = None
    for attempt in range(1, ATTEMPTS + 1):
        text = complete(messages)
        try:
            updates = core.parse_response(text, modules)
        except core.IdeasParseError as exc:
            last_error = exc
            log.warning("ideator reply %d/%d unusable: %s", attempt, ATTEMPTS, exc)
            messages = core.retry_messages(messages, text, exc)
            continue
        uncovered = [i for i in updates["feature_ideas"] if i.title == core.UNCOVERED_TITLE]
        if uncovered:
            log.warning("ideator: spec items not in the library: %s", uncovered[0].extra_parts)
        return updates
    raise LLMError(f"no valid part choices after {ATTEMPTS} attempts: {last_error}")
