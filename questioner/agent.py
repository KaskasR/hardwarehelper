"""Questioner uAgent: thin wrapper around questioner/llm.py (LLM, or fixture without a key).

Run: uv run python -m questioner.agent
Needs QUESTIONER_SEED, plus DEV_NAME in dev (see .env.example).
Receives messages.Task, replies messages.Result with updates for the questioner section.
"""

from __future__ import annotations

import asyncio

from uagents import Agent, Context

from questioner import core, llm
from shared import messages
from shared.config import agent_settings


def build_agent() -> Agent:
    settings = agent_settings("questioner")
    agent = Agent(**settings.agent_kwargs(), description="Questioner team, Circuit Design Agent")

    @agent.on_message(model=messages.Task, replies=messages.Result)
    async def handle_task(ctx: Context, sender: str, msg: messages.Task) -> None:
        state, feedback = messages.decode_task(msg)
        ctx.logger.info(f"task for project {state.project_id} ({len(feedback)} feedback issues)")
        # llm.run blocks on HTTP; keep the agent's event loop responsive.
        updates = await asyncio.to_thread(llm.run, state, feedback)
        await ctx.send(sender, messages.make_result(state.project_id, core.TEAM, updates))

    return agent


if __name__ == "__main__":
    build_agent().run()
