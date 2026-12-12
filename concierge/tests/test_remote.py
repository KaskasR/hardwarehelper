import asyncio
from types import SimpleNamespace

import pytest

from builder import core as builder_core
from concierge import chat
from concierge.remote import AgentRunner, AgentUnavailable, team_addresses
from ideator import core as ideator_core
from questioner import core as questioner_core
from reviewer import core as reviewer_core
from shared import messages

ADDRESSES = {t: f"agent1{t}" for t in ("questioner", "ideator", "builder", "reviewer")}
LOCAL = {
    "questioner": questioner_core.run,
    "ideator": ideator_core.run,
    "builder": builder_core.run,
}


class FakeCtx:
    """Stands in for uagents' Context: answers Tasks the way the team agents do."""

    def __init__(self, silent=()):
        self.silent = set(silent)
        self.sent = []

    async def send_and_receive(self, destination, message, response_type, timeout):
        team = next(t for t, a in ADDRESSES.items() if a == destination)
        self.sent.append((team, message.team, timeout))
        if team in self.silent:
            return None, SimpleNamespace(detail="Timeout waiting for response")
        state, feedback = messages.decode_task(message)
        if team == "reviewer":
            reply = messages.make_issue(
                state.project_id, message.team, reviewer_core.review(message.team, state)
            )
        else:
            reply = messages.make_result(state.project_id, team, LOCAL[team](state, feedback))
        assert isinstance(reply, response_type)
        # Real transport: JSON over the wire.
        return response_type.parse_raw(reply.json()), SimpleNamespace(detail="")


def run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def test_agent_runner_full_design():
    ctx = FakeCtx()
    state = run(AgentRunner(ctx, ADDRESSES).run("temperature display with an OLED"))
    assert state.questioner.spec and state.ideator.part_choices and state.builder.bom
    order = [(team, stage) for team, stage, _ in ctx.sent]
    assert order == [
        ("questioner", "questioner"),
        ("reviewer", "questioner"),
        ("ideator", "ideator"),
        ("reviewer", "ideator"),
        ("builder", "builder"),
        ("reviewer", "builder"),
    ]
    assert dict((t, to) for t, _, to in ctx.sent)["builder"] == 240


def test_agent_runner_stop_after_and_resume():
    ctx = FakeCtx()
    runner = AgentRunner(ctx, ADDRESSES)
    partial = run(runner.run("temperature display with an OLED", stop_after="questioner"))
    assert partial.builder.bom == []
    done = run(runner.resume(partial, "ideator"))
    assert done.builder.bom and done.questioner == partial.questioner


def test_silent_agent_becomes_friendly_reply():
    ctx = FakeCtx(silent={"builder"})
    with pytest.raises(AgentUnavailable, match="builder"):
        run(AgentRunner(ctx, ADDRESSES).run("temperature display with an OLED"))
    reply, conv = run(
        chat.respond(
            None,
            "temperature display with an OLED",
            0,
            AgentRunner(FakeCtx(silent={"builder"}), ADDRESSES),
        )
    )
    assert "the builder agent didn't respond" in reply.text and conv is None


def test_team_addresses():
    env = {f"{t.upper()}_ADDRESS": a for t, a in ADDRESSES.items()}
    assert team_addresses(env) == ADDRESSES
    del env["REVIEWER_ADDRESS"]
    assert team_addresses(env) is None
