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
from builder.lcsc import enrich_bom, priced_count
from shared import messages
from shared.config import agent_settings
from shared.schemas import Quote


def with_lcsc_credit(quote: Quote, priced: int) -> Quote:
    """LCSC's API terms ask us to credit them when their data is shown."""
    if not priced:
        return quote
    notes = " ".join(n for n in (quote.notes, "Pricing and stock: LCSC.") if n)
    return quote.model_copy(update={"notes": notes})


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
        updates["bom"] = await asyncio.to_thread(enrich_bom, updates["bom"])
        priced = priced_count(updates["bom"])
        ctx.logger.info(f"lcsc: {priced}/{len(updates['bom'])} lines priced")
        updates["quote"] = with_lcsc_credit(core.make_quote(updates["bom"]), priced)
        await ctx.send(sender, messages.make_result(state.project_id, core.TEAM, updates))

    return agent


if __name__ == "__main__":
    build_agent().run()
