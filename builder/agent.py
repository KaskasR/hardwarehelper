"""Builder uAgent: thin wrapper around builder/core.py.

Run: uv run python -m builder.agent
Needs BUILDER_SEED, plus DEV_NAME in dev (see .env.example).
Receives messages.Task, replies messages.Result with updates for the builder section.
"""

from __future__ import annotations

import asyncio
from typing import Any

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


def apply_lcsc(updates: dict[str, Any], **kw) -> int:
    """Enrich updates["bom"] from LCSC and recompute the quote. Does network I/O.

    Returns the number of lines LCSC priced. With no lines priced (no credentials,
    C_TODO, errors) `updates` is left exactly as core.run produced it.
    `kw` is passed to lcsc.lookup (fetch=, now=, nonce=) for tests.
    """
    bom = enrich_bom(updates["bom"], **kw)
    priced = priced_count(bom)
    if priced:
        updates["bom"] = bom
        updates["quote"] = with_lcsc_credit(core.make_quote(bom), priced)
    return priced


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
        priced = await asyncio.to_thread(apply_lcsc, updates)
        ctx.logger.info(f"lcsc: {priced}/{len(updates['bom'])} lines priced")
        await ctx.send(sender, messages.make_result(state.project_id, core.TEAM, updates))

    return agent


if __name__ == "__main__":
    build_agent().run()
