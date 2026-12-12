"""Concierge uAgent: the front door, reachable from ASI:One via the Agent Chat Protocol.

Run: uv run python -m concierge.agent   (needs CONCIERGE_SEED, plus DEV_NAME in dev)
Then open the Agent Inspector link printed in the log, click Connect -> Mailbox.

Chat Protocol usage verified 2026-12-12 against
https://innovationlab.fetch.ai/resources/docs/agent-communication/agent-chat-protocol
(AgentChatProtocol 0.3.0, uagents 0.26.1, uagents-core 0.4.12).

Scaffold behaviour: every chat message runs pipeline.run() in-process on the closest
fixture and replies with the rendered package.
TODO(owner A): replace the in-process call with Task/Result messages to the team agents
(addresses from <TEAM>_ADDRESS), keeping per-project state here.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    TextContent,
    chat_protocol_spec,
)

import pipeline
from concierge import core
from shared.config import agent_settings

log = logging.getLogger(__name__)


def reply_text(prompt: str) -> str:
    """What the Concierge says back for one user message."""
    prompt = core.clean_prompt(prompt)
    if not prompt:
        return "Describe the device you want to build, e.g. 'temperature display with an OLED'."
    try:
        state = pipeline.run(prompt)
    except pipeline.PipelineFailed as exc:
        return f"Sorry, the design did not pass review: {exc}"
    except Exception as exc:  # never crash the chat handler; tell the user instead
        log.exception("pipeline error")
        return (
            f"Sorry, something went wrong while designing that ({type(exc).__name__}). Try again."
        )
    return core.render_package(state)


def build_agent() -> Agent:
    settings = agent_settings("concierge")
    agent = Agent(
        **settings.agent_kwargs(),
        description="Describe a device; get parts, wiring and Arduino Uno firmware.",
    )
    chat_proto = Protocol(spec=chat_protocol_spec)

    @chat_proto.on_message(ChatMessage)
    async def handle_message(ctx: Context, sender: str, msg: ChatMessage) -> None:
        await ctx.send(
            sender,
            ChatAcknowledgement(timestamp=datetime.now(UTC), acknowledged_msg_id=msg.msg_id),
        )
        prompt = " ".join(item.text for item in msg.content if isinstance(item, TextContent))
        if not prompt:
            return  # session start/end markers etc.
        ctx.logger.info(f"chat from {sender}: {prompt!r}")
        await ctx.send(
            sender,
            ChatMessage(
                timestamp=datetime.now(UTC),
                content=[
                    TextContent(type="text", text=await asyncio.to_thread(reply_text, prompt))
                ],
            ),
        )

    @chat_proto.on_message(ChatAcknowledgement)
    async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement) -> None:
        ctx.logger.debug(f"ack from {sender} for {msg.acknowledged_msg_id}")

    agent.include(chat_proto, publish_manifest=True)
    return agent


if __name__ == "__main__":
    build_agent().run()
