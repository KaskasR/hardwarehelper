"""Builder uAgent: thin wrapper around builder/core.py.

Run: uv run python -m builder.agent
Needs BUILDER_SEED, plus DEV_NAME in dev (see .env.example).
Receives messages.Task, replies messages.Result with updates for the builder section.
"""

from __future__ import annotations

import asyncio

from uagents import Agent, Context

from builder import core
from builder.compile import compile_firmware
from shared import messages
from shared.config import agent_settings


def build_agent() -> Agent:
    settings = agent_settings("builder")
    agent = Agent(**settings.agent_kwargs(), description="Builder team, Circuit Design Agent")

    @agent.on_message(model=messages.Task, replies=messages.Result)
    async def handle_task(ctx: Context, sender: str, msg: messages.Task) -> None:
        state, feedback = messages.decode_task(msg)
        ctx.logger.info(f"task for project {state.project_id} ({len(feedback)} feedback issues)")
        updates = core.run(state, feedback)
        updates["firmware"] = await asyncio.to_thread(compile_firmware, updates["firmware"])
        ctx.logger.info(f"compile status: {updates['firmware'].compile_status}")
        await ctx.send(sender, messages.make_result(state.project_id, core.TEAM, updates))

    return agent


if __name__ == "__main__":
    build_agent().run()
