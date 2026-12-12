"""Reviewer uAgent: thin wrapper around reviewer/core.py.

Run: uv run python -m reviewer.agent   (needs REVIEWER_SEED, plus DEV_NAME in dev)
Receives messages.Task where `team` is the stage just finished; replies messages.Issue
with every issue found (errors and warnings) for that handoff.
"""

from __future__ import annotations

from uagents import Agent, Context

from reviewer import core
from shared import messages
from shared.config import agent_settings


def build_agent() -> Agent:
    settings = agent_settings("reviewer")
    agent = Agent(**settings.agent_kwargs(), description="Reviewer of the Circuit Design Agent")

    @agent.on_message(model=messages.Task, replies=messages.Issue)
    async def handle_task(ctx: Context, sender: str, msg: messages.Task) -> None:
        state, _ = messages.decode_task(msg)
        issues = core.review(msg.team, state)
        ctx.logger.info(f"review of {msg.team} for {state.project_id}: {len(issues)} issue(s)")
        await ctx.send(sender, messages.make_issue(state.project_id, msg.team, issues))

    return agent


if __name__ == "__main__":
    build_agent().run()
