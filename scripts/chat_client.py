"""Chat with a running Concierge from the terminal (no ASI:One needed).

    uv run python scripts/chat_client.py "temperature display with an OLED"
    uv run python scripts/chat_client.py "an alarm" "skip"          # several turns
    uv run python scripts/chat_client.py --to agent1q... "night light"

Starts a throwaway client agent on a local port, sends each message to the Concierge
(address from CONCIERGE_ADDRESS / CONCIERGE_SEED in .env, or --to) using the Agent Chat
Protocol, prints each reply, then exits. The Concierge must be running
(./scripts/run_agents.sh). If the Concierge uses a mailbox, replies arrive through
Agentverse (a few seconds slower).
"""

from __future__ import annotations

import argparse
import asyncio
import os
import secrets
import sys
import time
from datetime import UTC, datetime

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    MetadataContent,
    TextContent,
    chat_protocol_spec,
)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shared.config import agent_address  # noqa: E402  (repo root added above)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("messages", nargs="+", help="one or more chat turns, sent in order")
    parser.add_argument("--to", help="Concierge address (default: from .env)")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--timeout", type=float, default=300, help="seconds per reply")
    args = parser.parse_args()

    concierge = args.to or agent_address("concierge")
    if not concierge:
        print("No Concierge address: set CONCIERGE_SEED/CONCIERGE_ADDRESS or pass --to")
        return 2

    client = Agent(
        name="chat-client",
        seed=f"chat-client-{secrets.token_hex(16)}",  # fresh identity every run
        port=args.port,
        endpoint=[f"http://127.0.0.1:{args.port}/submit"],
        log_level="WARNING",
    )
    proto = Protocol(spec=chat_protocol_spec)
    turns = list(args.messages)
    replies: asyncio.Queue[ChatMessage] = asyncio.Queue()

    @proto.on_message(ChatMessage)
    async def on_reply(ctx: Context, sender: str, msg: ChatMessage) -> None:
        await ctx.send(
            sender,
            ChatAcknowledgement(timestamp=datetime.now(UTC), acknowledged_msg_id=msg.msg_id),
        )
        await replies.put(msg)

    @proto.on_message(ChatAcknowledgement)
    async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement) -> None:
        pass

    client.include(proto)

    @client.on_event("startup")
    async def converse(ctx: Context) -> None:
        await asyncio.sleep(2)  # let the client's registration land
        code = 0
        for text in turns:
            print(f"\n>>> {text}", flush=True)
            started = time.monotonic()
            msg = ChatMessage(
                timestamp=datetime.now(UTC), content=[TextContent(type="text", text=text)]
            )
            await ctx.send(concierge, msg)
            try:
                reply = await asyncio.wait_for(replies.get(), timeout=args.timeout)
            except TimeoutError:
                print(f"(no reply within {args.timeout:.0f} s)")
                code = 1
                break
            took = time.monotonic() - started
            for item in reply.content:
                if isinstance(item, TextContent):
                    print(item.text)
                elif isinstance(item, MetadataContent):
                    print(f"[card: {item.metadata.get('card_kind', '?')}]")
            print(f"--- reply in {took:.1f} s", flush=True)
        sys.stdout.flush()
        os._exit(code)  # stop the client agent's event loop immediately

    client.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
