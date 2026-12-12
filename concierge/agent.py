"""Concierge uAgent: the front door, reachable from ASI:One via the Agent Chat Protocol.

Run: uv run python -m concierge.agent   (needs CONCIERGE_SEED, plus DEV_NAME in dev)
Then open the Agent Inspector link printed in the log, click Connect -> Mailbox.

Chat Protocol usage verified 2026-12-12 against
https://innovationlab.fetch.ai/resources/docs/agent-communication/agent-chat-protocol
(AgentChatProtocol 0.3.0, uagents 0.26.1, uagents-core 0.4.12).

Each chat turn goes through concierge/chat.py: it may ask the Questioner's open
questions first (once), then runs the pipeline in-process and replies with the package.
Open conversations are kept in the agent's storage, keyed by sender address.
TODO(owner A): replace the in-process call with Task/Result messages to the team agents
(addresses from <TEAM>_ADDRESS), keeping per-project state here.
"""

from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime

from pydantic import ValidationError
from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    MetadataContent,
    TextContent,
    chat_protocol_spec,
)

from concierge import chat, core
from shared.config import agent_settings


def _conv_key(sender: str) -> str:
    return f"conversation:{sender}"


def load_conversation(storage, sender: str) -> core.Conversation | None:
    raw = storage.get(_conv_key(sender))
    if raw is None:
        return None
    try:
        return core.Conversation.model_validate(raw)
    except ValidationError:
        storage.remove(_conv_key(sender))  # stale format from an older version
        return None


def save_conversation(storage, sender: str, conv: core.Conversation | None) -> None:
    if conv is None:
        if storage.has(_conv_key(sender)):
            storage.remove(_conv_key(sender))
    else:
        storage.set(_conv_key(sender), conv.model_dump(mode="json"))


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
        conv = load_conversation(ctx.storage, sender)
        # The pipeline blocks on HTTP; keep the agent's event loop responsive.
        reply, conv = await asyncio.to_thread(chat.respond, conv, prompt, time.time())
        save_conversation(ctx.storage, sender, conv)
        ctx.logger.info(f"replied to {sender} ({'waiting for answers' if conv else 'done'})")
        content = [TextContent(type="text", text=reply.text)]
        if reply.card:  # ASI:One interactive card; other clients just show the text
            content.append(MetadataContent(type="metadata", metadata=reply.card))
        await ctx.send(sender, ChatMessage(timestamp=datetime.now(UTC), content=content))

    @chat_proto.on_message(ChatAcknowledgement)
    async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement) -> None:
        ctx.logger.debug(f"ack from {sender} for {msg.acknowledged_msg_id}")

    agent.include(chat_proto, publish_manifest=True)
    return agent


if __name__ == "__main__":
    build_agent().run()
