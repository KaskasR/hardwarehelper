"""Ideator LLM stage (ASI:One). The HTTP client and retry loop live in shared/llm.py.

Settings come from shared.llm.settings(): ASI1_API_KEY (no key -> fixture fallback),
ASI1_MODEL (default asi1-mini).
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from ideator import core
from library.schema import Module, load_all
from shared.llm import Complete, LLMError, ask_json, chat_json, settings
from shared.schemas import Issue, ProjectState

__all__ = ["LLMError", "run"]

log = logging.getLogger(__name__)


def run(
    state: ProjectState,
    feedback: list[Issue],
    *,
    complete: Complete | None = None,
    modules: Mapping[str, Module] | None = None,
) -> dict[str, Any]:
    """Ideator stage: LLM-picked parts from the library, or the fixture when no API key is set.

    `complete` lets tests inject a fake LLM; `modules` overrides the parts library.
    A reply that fails validation is retried once with the error fed back (shared.llm).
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

    updates = ask_json(
        core.build_messages(state, feedback, modules),
        complete,
        lambda text: core.parse_response(text, modules),
        what="part choices",
    )
    if updates["uncovered"]:
        log.warning("ideator: spec items not in the library: %s", updates["uncovered"])
    return updates
