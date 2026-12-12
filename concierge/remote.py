"""How the Concierge reaches the teams: in-process (`LocalRunner`) or by messaging the
team agents (`AgentRunner`). Owner A.

Both runners expose the same two async calls used by concierge/chat.py:
  run(prompt, stop_after=None) -> ProjectState      start a project
  resume(state, start_at)      -> ProjectState      continue an existing one
The stage order and the Reviewer retry rule live in pipeline.resume_async either way.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any, Protocol

import pipeline
from concierge import core
from shared import messages
from shared.config import agent_address
from shared.schemas import Issue, ProjectState

TEAMS = ("questioner", "ideator", "builder")
REMOTE_AGENTS = (*TEAMS, "reviewer")

# Seconds to wait for each agent's reply. LLM stages take a few seconds; the Builder may
# compile with arduino-cli (first compile of a library-heavy sketch can take a minute).
TIMEOUTS = {"questioner": 90, "ideator": 90, "builder": 240, "reviewer": 30}


class AgentUnavailable(RuntimeError):
    """A team agent didn't answer (not running, wrong address, or timed out)."""

    def __init__(self, team: str, detail: str):
        self.team = team
        super().__init__(f"the {team} agent didn't respond ({detail})")


class Runner(Protocol):
    async def run(self, prompt: str, stop_after: str | None = None) -> ProjectState: ...

    async def resume(self, state: ProjectState, start_at: str) -> ProjectState: ...


class LocalRunner:
    """Everything in this process (pipeline.run / pipeline.resume in a worker thread)."""

    async def run(self, prompt: str, stop_after: str | None = None) -> ProjectState:
        return await asyncio.to_thread(pipeline.run, prompt, stop_after=stop_after)

    async def resume(self, state: ProjectState, start_at: str) -> ProjectState:
        return await asyncio.to_thread(pipeline.resume, state, start_at=start_at)


class AgentRunner:
    """Each stage is a Task message to that team's agent; reviews go to the Reviewer agent.

    `ctx` is the uagents Context of the chat handler (anything with send_and_receive).
    """

    def __init__(self, ctx: Any, addresses: Mapping[str, str]):
        self.ctx = ctx
        self.addresses = dict(addresses)

    async def _ask(self, agent: str, msg: Any, response_type: type) -> Any:
        reply, status = await self.ctx.send_and_receive(
            self.addresses[agent], msg, response_type=response_type, timeout=TIMEOUTS[agent]
        )
        if reply is None:
            raise AgentUnavailable(agent, getattr(status, "detail", "") or "no reply")
        return reply

    async def call_team(
        self, stage: str, state: ProjectState, feedback: list[Issue]
    ) -> dict[str, Any]:
        reply = await self._ask(stage, messages.make_task(state, stage, feedback), messages.Result)
        return messages.decode_result(reply)

    async def review(self, stage: str, state: ProjectState) -> list[Issue]:
        reply = await self._ask("reviewer", messages.make_task(state, stage, []), messages.Issue)
        return messages.decode_issue(reply)

    async def run(self, prompt: str, stop_after: str | None = None) -> ProjectState:
        return await self._resume(core.new_project(prompt), None, stop_after)

    async def resume(self, state: ProjectState, start_at: str) -> ProjectState:
        return await self._resume(state, start_at, None)

    async def _resume(
        self, state: ProjectState, start_at: str | None, stop_after: str | None
    ) -> ProjectState:
        return await pipeline.resume_async(
            state,
            order=TEAMS,
            call_team=self.call_team,
            review=self.review,
            start_at=start_at,
            stop_after=stop_after,
        )


def team_addresses(environ: Mapping[str, str] | None = None) -> dict[str, str] | None:
    """Addresses of the four team agents, or None if any is unknown."""
    found = {agent: agent_address(agent, environ) for agent in REMOTE_AGENTS}
    if not all(found.values()):
        return None
    return found  # type: ignore[return-value]
