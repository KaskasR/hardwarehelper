"""Ideator: pick parts from library/ and suggest features. Pure: no network, no uagents.

Owner A. Writes only ProjectState.ideator (part_choices, feature_ideas).
"""

from __future__ import annotations

from typing import Any

from shared.fixtures import DEFAULT_FIXTURE, load_json
from shared.schemas import FeatureIdea, Issue, PartChoice, ProjectState

TEAM = "ideator"


def run(state: ProjectState, feedback: list[Issue]) -> dict[str, Any]:
    """Return updates for the ideator section.

    TODO(owner A): choose parts from library/modules/*.yaml based on state.questioner.spec;
    use `feedback` (e.g. duplicate I2C address) to pick differently on retries.
    """
    data = load_json(state.fixture_id or DEFAULT_FIXTURE, "part_choices.json")
    return {
        "part_choices": [PartChoice.model_validate(p) for p in data["part_choices"]],
        "feature_ideas": [FeatureIdea.model_validate(f) for f in data["feature_ideas"]],
    }
