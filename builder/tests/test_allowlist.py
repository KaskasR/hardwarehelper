"""Team agents accept Tasks only from the Concierge. No network: handlers are called directly."""

import asyncio

import pytest
from uagents import Model
from uagents_core.identity import Identity

from builder import agent as builder_agent
from builder.allowlist import SenderPolicy, sender_policy
from pipeline import run as run_pipeline
from reviewer import agent as reviewer_agent
from shared import messages

CONCIERGE = Identity.from_seed("pytest-only-seed-concierge", 0).address
STRANGER = Identity.from_seed("pytest-only-seed-stranger", 0).address


# ---------------------------------------------------------------- pure policy


def test_explicit_concierge_address():
    policy = sender_policy({"AGENT_ENV": "prod", "CONCIERGE_ADDRESS": CONCIERGE})
    assert policy.allowed == CONCIERGE
    assert policy.accepts(CONCIERGE)
    assert not policy.accepts(STRANGER)


def test_address_derived_from_concierge_seed():
    policy = sender_policy({"AGENT_ENV": "dev", "CONCIERGE_SEED": "pytest-only-seed-concierge"})
    assert policy.allowed == CONCIERGE
    assert not policy.accepts(STRANGER)


def test_unknown_concierge_dev_accepts_anyone():
    policy = sender_policy({"AGENT_ENV": "dev"})
    assert policy.allowed is None
    assert policy.accepts(STRANGER)
    level, line = policy.startup_message()
    assert level == "warning" and "ANY sender" in line


def test_unknown_concierge_prod_accepts_nobody():
    policy = sender_policy({"AGENT_ENV": "prod"})
    assert not policy.accepts(CONCIERGE)
    level, line = policy.startup_message()
    assert level == "error" and "ignoring ALL" in line


def test_known_concierge_startup_line():
    level, line = SenderPolicy(allowed=CONCIERGE, env="prod").startup_message()
    assert level == "info" and CONCIERGE in line


# ---------------------------------------------------------------- agent handlers


class _Logger:
    def __init__(self):
        self.lines: list[tuple[str, str]] = []

    def __getattr__(self, level):
        return lambda line: self.lines.append((level, line))


class _Ctx:
    def __init__(self):
        self.logger = _Logger()
        self.sent: list[tuple[str, object]] = []

    async def send(self, to, msg):
        self.sent.append((to, msg))


def _task_handler(agent):
    digest = Model.build_schema_digest(messages.Task)
    return agent._protocol.signed_message_handlers[digest]


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("AGENT_ENV", "dev")
    monkeypatch.setenv("DEV_NAME", "pytest")
    monkeypatch.setenv("BUILDER_SEED", "pytest-only-seed-builder")
    monkeypatch.setenv("REVIEWER_SEED", "pytest-only-seed-reviewer")


def _call(module, sender, team):
    policy = SenderPolicy(allowed=CONCIERGE, env="prod")
    handler = _task_handler(module.build_agent(policy))
    ctx = _Ctx()
    task = messages.make_task(run_pipeline("temperature display with an OLED"), team, [])
    # A private loop, not asyncio.run(): that clears the current loop, which uagents'
    # Agent() needs in later tests (same reason as pipeline.resume).
    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(handler(ctx, sender, task))
    finally:
        loop.close()
    return ctx


@pytest.mark.parametrize("module", [builder_agent, reviewer_agent])
def test_stranger_is_ignored(env, module):
    ctx = _call(module, STRANGER, "builder")
    assert ctx.sent == []
    assert ("warning", f"ignored task from {STRANGER}: not the Concierge") in ctx.logger.lines


def test_reviewer_answers_the_concierge(env):
    ctx = _call(reviewer_agent, CONCIERGE, "builder")
    assert [to for to, _ in ctx.sent] == [CONCIERGE]
