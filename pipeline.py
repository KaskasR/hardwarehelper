"""Run the whole flow in-process: no agents. Network only if ASI1_API_KEY is set (Questioner).

    uv run python -m pipeline "temperature display with an OLED"

Order: Concierge starts the project -> Questioner -> Ideator -> Builder. After each
stage the Reviewer checks run. Any "error" issue sends work back to the team that owns
it (and re-runs every later stage up to the current one), at most MAX_RETRIES times.
The builder stage also compiles its firmware with arduino-cli (builder/compile.py), so
a sketch that fails to compile is sent back to the Builder like any other error.
Co-owned: changes here affect both owners.
"""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Awaitable, Callable, Sequence
from typing import Any

from builder import core as builder_core
from builder.compile import compile_firmware
from concierge import core as concierge_core
from ideator import llm as ideator_llm
from questioner import llm as questioner_llm
from reviewer import core as reviewer_core
from shared.schemas import Issue, ProjectState, apply_result

MAX_RETRIES = 2

TeamFn = Callable[[ProjectState, list[Issue]], dict]


def build_and_compile(state: ProjectState, feedback: list[Issue]) -> dict:
    """Builder stage: core.run, then compile the firmware (not_run if arduino-cli is missing)."""
    updates = builder_core.run(state, feedback)
    if updates.get("firmware") is not None:
        updates["firmware"] = compile_firmware(updates["firmware"])
    return updates


DEFAULT_TEAMS: tuple[tuple[str, TeamFn], ...] = (
    ("questioner", questioner_llm.run),
    ("ideator", ideator_llm.run),
    ("builder", build_and_compile),
)


class PipelineFailed(RuntimeError):
    def __init__(self, stage: str, issues: list[Issue], state: ProjectState):
        self.stage, self.issues, self.state = stage, issues, state
        lines = "; ".join(f"[{i.team}] {i.message}" for i in issues)
        super().__init__(f"Reviewer rejected {stage!r} after {MAX_RETRIES} retries: {lines}")


def run(
    prompt: str,
    *,
    project_id: str | None = None,
    teams: Sequence[tuple[str, TeamFn]] = DEFAULT_TEAMS,
    max_retries: int = MAX_RETRIES,
    stop_after: str | None = None,
) -> ProjectState:
    """Run every stage with Reviewer checks between them; return the final state.

    `stop_after="questioner"` returns right after that stage (and its checks), so the
    Concierge can ask follow-up questions; continue later with `resume`.
    """
    state = concierge_core.new_project(prompt, project_id=project_id)
    return resume(state, teams=teams, max_retries=max_retries, stop_after=stop_after)


CallTeam = Callable[[str, ProjectState, list[Issue]], Awaitable[dict[str, Any]]]
Review = Callable[[str, ProjectState], Awaitable[list[Issue]]]


def resume(
    state: ProjectState,
    *,
    start_at: str | None = None,
    teams: Sequence[tuple[str, TeamFn]] = DEFAULT_TEAMS,
    max_retries: int = MAX_RETRIES,
    stop_after: str | None = None,
) -> ProjectState:
    """Run stages from `start_at` (default: the first) onward, on an existing state.

    Earlier stages are treated as done, but a Reviewer error can still send work back
    to them (the retry rule is the same as in `run`). In-process: each team is a function.
    """
    fns = dict(teams)

    async def call_team(stage: str, st: ProjectState, feedback: list[Issue]) -> dict[str, Any]:
        return fns[stage](st, feedback)

    async def review(stage: str, st: ProjectState) -> list[Issue]:
        return reviewer_core.review(stage, st)

    # A private loop, not asyncio.run(): asyncio.run() clears the thread's current loop,
    # which breaks code that later calls asyncio.get_event_loop() (uagents' Agent() does).
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(
            resume_async(
                state,
                order=[name for name, _ in teams],
                call_team=call_team,
                review=review,
                start_at=start_at,
                max_retries=max_retries,
                stop_after=stop_after,
            )
        )
    finally:
        loop.close()


async def resume_async(
    state: ProjectState,
    *,
    order: Sequence[str],
    call_team: CallTeam,
    review: Review,
    start_at: str | None = None,
    max_retries: int = MAX_RETRIES,
    stop_after: str | None = None,
) -> ProjectState:
    """The stage loop and retry rule, independent of how teams are reached.

    `call_team(stage, state, feedback)` returns that team's section updates and
    `review(stage, state)` returns the Reviewer's issues. `resume` passes local
    functions; the Concierge passes ones that message the team agents.
    """
    first = order.index(start_at) if start_at else 0

    for idx, stage in enumerate(order):
        if idx < first:
            continue
        state = apply_result(state, stage, await call_team(stage, state, []))
        retries = 0
        while True:
            issues = await review(stage, state)
            errors = reviewer_core.errors(issues)
            if not errors:
                break
            if retries >= max_retries:
                raise PipelineFailed(stage, errors, state)
            retries += 1
            # Send the failure back to its owner, then redo every stage after it.
            owners = {e.team for e in errors if e.team in order[: idx + 1]} or {stage}
            start = min(order.index(t) for t in owners)
            for name in order[start : idx + 1]:
                feedback = [e for e in errors if e.team == name]
                state = apply_result(state, name, await call_team(name, state, feedback))

        state = apply_result(state, "reviewer", {"issues": [*state.reviewer.issues, *issues]})
        if stage == stop_after:
            break

    return state


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print('usage: uv run python -m pipeline "describe your device"', file=sys.stderr)
        return 2
    try:
        state = run(" ".join(args))
    except PipelineFailed as exc:
        print(f"Pipeline failed: {exc}", file=sys.stderr)
        return 1
    print(concierge_core.render_package(state))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
