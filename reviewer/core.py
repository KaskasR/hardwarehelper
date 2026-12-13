"""Reviewer: which checks run at which handoff. Pure: no network, no uagents.

Owner B. Writes only ProjectState.reviewer (issues).
"""

from __future__ import annotations

from collections.abc import Callable

from reviewer import checks
from shared.schemas import Issue, ProjectState

TEAM = "reviewer"

Check = Callable[[ProjectState], list[Issue]]

# Checks run after each team finishes its stage.
CHECKS_AFTER: dict[str, tuple[Check, ...]] = {
    "questioner": (checks.spec_complete,),
    "ideator": (
        checks.parts_valid,
        checks.parts_in_library,
        checks.uncovered_items,
        checks.threshold_missing,
    ),
    "builder": (
        checks.wiring_valid,
        checks.parts_powered,
        checks.pins_capable,
        checks.module_pins_wired,
        checks.i2c_address_conflict,
        checks.firmware_valid,
        checks.libraries_pinned,
        checks.logic_voltage_unverified,
        checks.sketch_matches_wiring,
        checks.lcsc_unknown,
        checks.price_missing,
        checks.out_of_stock,
    ),
}


def review(stage: str, state: ProjectState) -> list[Issue]:
    """All issues (errors and warnings) for the handoff after `stage`."""
    return [issue for check in CHECKS_AFTER.get(stage, ()) for issue in check(state)]


def errors(issues: list[Issue]) -> list[Issue]:
    return [i for i in issues if i.severity == "error"]
