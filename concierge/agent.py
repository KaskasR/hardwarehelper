"""Concierge uAgent: the front door, reachable from ASI:One via the Agent Chat Protocol.

Run: uv run python -m concierge.agent   (needs CONCIERGE_SEED, plus DEV_NAME in dev)
Then open the Agent Inspector link printed in the log, click Connect -> Mailbox.

Chat Protocol usage verified 2026-12-12 against
https://innovationlab.fetch.ai/resources/docs/agent-communication/agent-chat-protocol
(AgentChatProtocol 0.3.0, uagents 0.26.1, uagents-core 0.4.12).

Each chat turn goes through concierge/chat.py: it may ask the Questioner's open
questions first (once), then designs and replies with the package. Open conversations
are kept in the agent's storage, keyed by sender address.

CONCIERGE_MODE (in .env):
  local  (default) run every stage in this process
  agents           send each stage to the team agents (Task/Result messages); addresses
                   come from <TEAM>_ADDRESS or are derived from <TEAM>_SEED. Falls back
                   to local, with a warning, if any address is unknown.
"""

from __future__ import annotations

import os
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
from concierge.remote import AgentRunner, LocalRunner, team_addresses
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


def concierge_mode() -> str:
    mode = os.environ.get("CONCIERGE_MODE", "").strip().lower() or "local"
    if mode not in ("local", "agents"):
        raise ValueError(f"CONCIERGE_MODE must be 'local' or 'agents', got {mode!r}")
    return mode


def build_agent() -> Agent:
    settings = agent_settings("concierge")  # also loads .env
    addresses = team_addresses() if concierge_mode() == "agents" else None
    agent = Agent(
        **settings.agent_kwargs(),
        description="Describe a device; get parts, wiring and Arduino Uno firmware.",
        # A design takes tens of seconds; without this, a second user waits for the first.
        handle_messages_concurrently=True,
    )
    chat_proto = Protocol(spec=chat_protocol_spec)

    @agent.on_event("startup")
    async def announce_mode(ctx: Context) -> None:
        if addresses:
            ctx.logger.info(f"mode: agents ({', '.join(addresses)})")
        elif concierge_mode() == "agents":
            ctx.logger.warning("mode: agents requested but team addresses unknown; using local")
        else:
            ctx.logger.info("mode: local (all stages in this process)")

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
        runner = AgentRunner(ctx, addresses) if addresses else LocalRunner()
        reply, conv = await chat.respond(conv, prompt, time.time(), runner)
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
