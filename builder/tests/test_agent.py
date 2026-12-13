import json

import pytest

from builder import core, lcsc
from builder.agent import apply_lcsc, build_agent
from shared.fixtures import FIXTURE_IDS, load_json
from shared.schemas import IdeatorSection, PartChoice, ProjectState


def test_agent_builds(monkeypatch):
    """Wiring smoke test: constructs the uAgent without running it (no network)."""
    monkeypatch.setenv("AGENT_ENV", "dev")
    monkeypatch.setenv("DEV_NAME", "pytest")
    monkeypatch.setenv("BUILDER_SEED", "pytest-only-seed-builder")
    agent = build_agent()
    assert agent.name == "builder-dev-pytest"
    assert agent.address.startswith("agent1")


# ---------------------------------------------------------------- LCSC enrichment step
# All keys, secrets and prices below are SYNTHETIC test values, not real LCSC data.


@pytest.fixture(autouse=True)
def _clean_lcsc(monkeypatch):
    lcsc.clear_cache()
    monkeypatch.delenv("LCSC_API_KEY", raising=False)
    monkeypatch.delenv("LCSC_API_SECRET", raising=False)
    yield
    lcsc.clear_cache()


def _library_updates(fid: str) -> dict:
    choices = [
        PartChoice.model_validate(c) for c in load_json(fid, "part_choices.json")["part_choices"]
    ]
    state = ProjectState(
        project_id="p", prompt="x", fixture_id=fid, ideator=IdeatorSection(part_choices=choices)
    )
    return core.run(state, [])


class FakeFetch:
    """Answers every C-number with one SYNTHETIC USD price tier; records requested parts."""

    def __init__(self):
        self.parts: list[str] = []

    def __call__(self, url: str, timeout: float) -> bytes:
        part = url.split("?")[0].rsplit("/", 1)[1]
        self.parts.append(part)
        result = {"number": part, "quantity": 100, "prices": [{"min_qty": 1, "price": 0.5}]}
        return json.dumps({"success": True, "result": result}).encode()


@pytest.mark.parametrize("fid", FIXTURE_IDS)
def test_apply_lcsc_without_credentials_leaves_core_output_unchanged(fid):
    updates = _library_updates(fid)
    before = dict(updates)
    fetch = FakeFetch()
    assert apply_lcsc(updates, fetch=fetch) == 0
    assert fetch.parts == []
    assert updates == before
    assert updates["bom"] is before["bom"] and updates["quote"] is before["quote"]
    assert updates["quote"].source == "LIBRARY"
    assert all(b.source == "LIBRARY" for b in updates["bom"])


@pytest.mark.parametrize("fid", FIXTURE_IDS)
def test_apply_lcsc_prices_only_real_c_numbers(monkeypatch, fid):
    monkeypatch.setenv("LCSC_API_KEY", "synthetic-key")
    monkeypatch.setenv("LCSC_API_SECRET", "synthetic-secret")
    updates = _library_updates(fid)
    real = [b.ref for b in updates["bom"] if b.pcb.lcsc != "C_TODO"]
    todo = [b.ref for b in updates["bom"] if b.pcb.lcsc == "C_TODO"]
    assert real  # main's library has real C-numbers (Uno at least)
    fetch = FakeFetch()

    assert apply_lcsc(updates, fetch=fetch) == len(real)
    assert "C_TODO" not in fetch.parts
    for b in updates["bom"]:
        if b.ref in real:
            assert (b.source, b.pcb.unit_price_usd, b.pcb.stock) == ("LIVE", 0.5, 100)
        else:
            assert (b.source, b.pcb.unit_price_usd) == ("LIBRARY", None)
    q = updates["quote"]
    assert q.missing_prices == todo
    assert q.source == ("LIVE" if not todo else "LIBRARY")
    assert q.notes.endswith("Pricing and stock: LCSC.")
    if todo:
        assert q.pcb_parts_total_usd is None
        assert q.notes.startswith("Some prices unknown (no LCSC data).")


def test_apply_lcsc_all_lookups_failing_leaves_output_unchanged(monkeypatch):
    monkeypatch.setenv("LCSC_API_KEY", "synthetic-key")
    monkeypatch.setenv("LCSC_API_SECRET", "synthetic-secret")
    updates = _library_updates(FIXTURE_IDS[0])
    before = dict(updates)

    def failing(url, timeout):
        raise lcsc.FetchError("HTTP 403")

    assert apply_lcsc(updates, fetch=failing) == 0
    assert updates == before


# ---------------------------------------------------------------- task handler failures


def _run(coro):
    """A private loop, not asyncio.run(): that clears the thread's loop, which later
    Agent() constructions in this session still need."""
    import asyncio

    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _task(state: ProjectState):
    from shared import messages

    return messages.make_task(state, "builder", [])


def test_handle_task_safely_replies_with_the_build(monkeypatch):
    import logging

    from builder import agent
    from shared import messages

    monkeypatch.setattr(agent, "compile_firmware", lambda fw: fw)  # no arduino-cli
    state = ProjectState(project_id="p1", prompt="x", fixture_id=FIXTURE_IDS[0])
    reply = _run(agent.handle_task_safely(_task(state), logging.getLogger("t")))
    assert (reply.project_id, reply.team) == ("p1", "builder")
    updates = messages.decode_result(reply)
    assert updates["bom"] and updates["wiring"] and updates["firmware"]


def test_handle_task_safely_replies_with_no_updates_when_core_raises(monkeypatch, caplog):
    """A crash must still answer, or the Concierge waits out its 240 s timeout."""
    import logging

    from builder import agent
    from builder.firmware import FirmwareError
    from shared import messages

    def boom(state, feedback):
        raise FirmwareError("SW13 (push_button): unresolved placeholder {PIN_SIG}.")

    monkeypatch.setattr(agent.core, "run", boom)
    state = ProjectState(project_id="p2", prompt="x")
    with caplog.at_level(logging.ERROR):
        reply = _run(agent.handle_task_safely(_task(state), logging.getLogger("t")))
    assert (reply.project_id, reply.team) == ("p2", "builder")
    assert messages.decode_result(reply) == {}
    assert "p2 failed" in caplog.text and "FirmwareError" in caplog.text


def test_handle_task_safely_survives_a_malformed_payload():
    import logging

    from builder import agent
    from shared import messages

    msg = messages.Task(project_id="p3", team="builder", payload="not json")
    reply = _run(agent.handle_task_safely(msg, logging.getLogger("t")))
    assert reply.project_id == "p3" and messages.decode_result(reply) == {}
