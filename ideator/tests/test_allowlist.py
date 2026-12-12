"""The ideator agent only takes Tasks from the Concierge (policy: builder/allowlist.py)."""

import asyncio

import pytest
from uagents_core.models import Model

from builder.allowlist import SenderPolicy
from concierge import core as concierge_core
from ideator import agent as ideator_agent
from shared import messages

CONCIERGE = "agent1qconcierge"
STRANGER = "agent1qstranger"


class _Logger:
    def __init__(self):
        self.lines = []

    def __getattr__(self, level):
        return lambda line: self.lines.append((level, line))


class _Ctx:
    def __init__(self):
        self.logger = _Logger()
        self.sent = []

    async def send(self, to, msg):
        self.sent.append((to, msg))


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("AGENT_ENV", "dev")
    monkeypatch.setenv("DEV_NAME", "pytest")
    monkeypatch.setenv("IDEATOR_SEED", "pytest-only-seed-ideator")


def _call(sender):
    agent = ideator_agent.build_agent(SenderPolicy(allowed=CONCIERGE, env="prod"))
    handler = agent._protocol.signed_message_handlers[Model.build_schema_digest(messages.Task)]
    ctx = _Ctx()
    state = concierge_core.new_project("temperature display with an OLED", project_id="p")
    loop = asyncio.new_event_loop()  # private loop: keeps the thread's loop for Agent()
    try:
        loop.run_until_complete(handler(ctx, sender, messages.make_task(state, "ideator", [])))
    finally:
        loop.close()
    return ctx


def test_stranger_is_ignored():
    ctx = _call(STRANGER)
    assert ctx.sent == []
    assert ("warning", f"ignored task from {STRANGER}: not the Concierge") in ctx.logger.lines


def test_concierge_gets_a_result():
    ctx = _call(CONCIERGE)
    assert [to for to, _ in ctx.sent] == [CONCIERGE]
    assert isinstance(ctx.sent[0][1], messages.Result)
