"""Questioner: turn the user's prompt into a Spec + assumptions. Pure: no network, no uagents.

Owner A. Writes only ProjectState.questioner (spec, assumptions).
"""

from __future__ import annotations

from typing import Any

from shared.fixtures import DEFAULT_FIXTURE, load_json
from shared.schemas import Assumption, Issue, ProjectState, Spec

TEAM = "questioner"


def run(state: ProjectState, feedback: list[Issue]) -> dict[str, Any]:
    """Return updates for the questioner section.

    `feedback` holds Reviewer issues from a failed check (empty on the first try).
    TODO(owner A): real clarifying questions + spec building; use `feedback` on retries.
    """
    data = load_json(state.fixture_id or DEFAULT_FIXTURE, "spec.json")
    return {
        "spec": Spec.model_validate(data["spec"]),
        "assumptions": [Assumption.model_validate(a) for a in data["assumptions"]],
    }
