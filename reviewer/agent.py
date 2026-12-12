"""Reviewer uAgent: thin wrapper around reviewer/core.py.

Run: uv run python -m reviewer.agent   (needs REVIEWER_SEED, plus DEV_NAME in dev)
Receives messages.Task where `team` is the stage just finished; replies messages.Issue
with every issue found (errors and warnings) for that handoff.
Tasks from anyone but the Concierge are ignored (builder/allowlist.py).
"""

from __future__ import annotations

from uagents import Agent, Context

from builder.allowlist import SenderPolicy, sender_policy
from reviewer import core
from shared import messages
from shared.config import agent_settings


def build_agent(policy: SenderPolicy | None = None) -> Agent:
    settings = agent_settings("reviewer")
    policy = policy or sender_policy()
    agent = Agent(**settings.agent_kwargs(), description="Reviewer of the Circuit Design Agent")

    @agent.on_event("startup")
    async def log_policy(ctx: Context) -> None:
        level, line = policy.startup_message()
        getattr(ctx.logger, level)(line)

    @agent.on_message(model=messages.Task, replies=messages.Issue)
    async def handle_task(ctx: Context, sender: str, msg: messages.Task) -> None:
        if not policy.accepts(sender):
            ctx.logger.warning(policy.rejection_message(sender))
            return
        state, _ = messages.decode_task(msg)
        issues = core.review(msg.team, state)
        ctx.logger.info(f"review of {msg.team} for {state.project_id}: {len(issues)} issue(s)")
        await ctx.send(sender, messages.make_issue(state.project_id, msg.team, issues))

    return agent


if __name__ == "__main__":
    build_agent().run()
