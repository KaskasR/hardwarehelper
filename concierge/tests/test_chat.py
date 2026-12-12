import pytest

import pipeline
from builder import core as builder_core
from concierge import chat, core
from ideator import core as ideator_core
from shared.schemas import Spec

QUESTION = "Will it be used indoors or outdoors?"


class Recorder:
    def __init__(self):
        self.questioner_prompts = []
        self.ideator_calls = 0


@pytest.fixture
def rec(monkeypatch):
    """Route chat's pipeline calls through fake, offline teams."""
    rec = Recorder()

    def questioner(state, feedback):
        rec.questioner_prompts.append(state.prompt)
        answered = core.ANSWERS_HEADER in state.prompt
        ask = "vague" in state.prompt and not answered
        spec = Spec(
            summary="answered spec" if answered else "first spec",
            power="USB 5V",
            outputs=["display"],
            open_questions=[QUESTION] if ask else [],
            source="LLM",
        )
        return {"spec": spec, "assumptions": []}

    def ideator(state, feedback):
        rec.ideator_calls += 1
        return ideator_core.run(state, feedback)

    teams = (("questioner", questioner), ("ideator", ideator), ("builder", builder_core.run))
    real_run, real_resume = pipeline.run, pipeline.resume

    def run(*args, **kwargs):
        return real_run(*args, **{"teams": teams, **kwargs})

    def resume(*args, **kwargs):
        return real_resume(*args, **{"teams": teams, **kwargs})

    monkeypatch.setattr(pipeline, "run", run)
    monkeypatch.setattr(pipeline, "resume", resume)
    return rec


def test_clear_request_designs_immediately(rec):
    reply, conv = chat.respond(None, "temperature display with an OLED", now=0)
    assert conv is None
    assert reply.startswith("# Circuit design: temperature display with an OLED")
    assert len(rec.questioner_prompts) == 1 and rec.ideator_calls == 1


def test_open_questions_are_asked_first(rec):
    reply, conv = chat.respond(None, "@agent1abc vague temperature display", now=100)
    assert QUESTION in reply and "skip" in reply
    assert conv is not None and conv.questions == [QUESTION]
    assert conv.prompt == "vague temperature display" and conv.updated_at == 100
    assert rec.ideator_calls == 0  # stopped after the questioner


def test_answers_rerun_with_request_plus_answers(rec):
    _, conv = chat.respond(None, "vague temperature display", now=0)
    reply, conv = chat.respond(conv, "Indoors, in my bedroom", now=60)
    assert conv is None
    assert reply.startswith("# Circuit design: vague temperature display\n")
    assert "answered spec" in reply
    second = rec.questioner_prompts[-1]
    assert "Indoors, in my bedroom" in second and QUESTION in second


def test_never_asks_twice(rec, monkeypatch):
    """Even if the second spec still has open questions, the design is delivered."""
    monkeypatch.setattr(core, "ANSWERS_HEADER", "header-the-fake-never-matches")
    _, conv = chat.respond(None, "vague temperature display", now=0)
    reply, conv = chat.respond(conv, "no idea", now=60)
    assert conv is None and reply.startswith("# Circuit design")


def test_skip_uses_first_spec_without_rerunning_questioner(rec):
    _, conv = chat.respond(None, "vague temperature display", now=0)
    reply, conv = chat.respond(conv, "Just build it!", now=60)
    assert conv is None
    assert "first spec" in reply
    assert len(rec.questioner_prompts) == 1


def test_start_over(rec):
    _, conv = chat.respond(None, "vague temperature display", now=0)
    reply, conv = chat.respond(conv, "start over", now=60)
    assert reply == core.RESET_TEXT and conv is None


def test_expired_conversation_is_a_new_request(rec):
    _, conv = chat.respond(None, "vague temperature display", now=0)
    later = core.CONVERSATION_TTL_S + 1
    reply, conv = chat.respond(conv, "plant moisture alarm with a buzzer", now=later)
    assert reply.startswith("# Circuit design: plant moisture alarm with a buzzer")
    assert conv is None


def test_empty_message_keeps_conversation(rec):
    _, conv = chat.respond(None, "vague temperature display", now=0)
    reply, kept = chat.respond(conv, "@agent1abc", now=10)
    assert reply == core.HELP_TEXT and kept == conv


def test_errors_become_friendly_replies(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("network down")

    monkeypatch.setattr(pipeline, "run", boom)
    reply, conv = chat.respond(None, "temperature display", now=0)
    assert reply.startswith("Sorry, something went wrong") and conv is None
