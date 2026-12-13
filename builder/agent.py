"""Builder uAgent: thin wrapper around builder/core.py.

Run: uv run python -m builder.agent
Needs BUILDER_SEED, plus DEV_NAME in dev (see .env.example).
Receives messages.Task, replies messages.Result with updates for the builder section.
Tasks from anyone but the Concierge are ignored (builder/allowlist.py).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from uagents import Agent, Context

from builder import core
from builder.allowlist import SenderPolicy, sender_policy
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


def build_agent(policy: SenderPolicy | None = None) -> Agent:
    settings = agent_settings("builder")
    policy = policy or sender_policy()
    agent = Agent(**settings.agent_kwargs(), description="Builder team, Circuit Design Agent")

    @agent.on_event("startup")
    async def log_policy(ctx: Context) -> None:
        level, line = policy.startup_message()
        getattr(ctx.logger, level)(line)

    @agent.on_message(model=messages.Task, replies=messages.Result)
    async def handle_task(ctx: Context, sender: str, msg: messages.Task) -> None:
        if not policy.accepts(sender):
            ctx.logger.warning(policy.rejection_message(sender))
            return
        await ctx.send(sender, await handle_task_safely(msg, ctx.logger))

    return agent


async def handle_task_safely(msg: messages.Task, log: logging.Logger) -> messages.Result:
    """Do one Task and build the Result. Never raises.

    If anything fails (bad payload, core.run raising, e.g. FirmwareError when the Uno
    runs out of pins), log it and reply with no updates. The Concierge then hears back
    at once and the Reviewer rejects the empty build, instead of the Concierge waiting
    out its 240 s timeout and telling the user the Builder is down.
    """
    try:
        state, feedback = messages.decode_task(msg)
        log.info(f"task for project {state.project_id} ({len(feedback)} feedback issues)")
        updates = core.run(state, feedback)
        updates["firmware"] = await asyncio.to_thread(compile_firmware, updates["firmware"])
        log.info(f"compile status: {updates['firmware'].compile_status}")
        priced = await asyncio.to_thread(apply_lcsc, updates)
        log.info(f"lcsc: {priced}/{len(updates['bom'])} lines priced")
    except Exception:  # noqa: BLE001 (any failure must still produce a reply)
        log.exception(f"task for project {msg.project_id} failed; replying with no updates")
        updates = {}
    return messages.make_result(msg.project_id, core.TEAM, updates)


if __name__ == "__main__":
    build_agent().run()
