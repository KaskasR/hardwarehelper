import asyncio
import json

import pytest

import pipeline
from builder import core as builder_core
from concierge import chat, core
from ideator import core as ideator_core
from shared.schemas import QuestionChoices, Spec

QUESTION = "Will it be used indoors or outdoors?"
OPTIONS = ["Indoors", "Outdoors"]


def respond(*args, **kwargs):
    """Run the async chat turn on a private loop (keeps the thread's loop untouched)."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(chat.respond(*args, **kwargs))
    finally:
        loop.close()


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
        choices = [QuestionChoices(question=QUESTION, options=OPTIONS)] if ask else []
        return {"spec": spec, "assumptions": [], "choices": choices}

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
    reply, conv = respond(None, "temperature display with an OLED", now=0)
    assert conv is None
    assert reply.text.startswith("# Circuit design: temperature display with an OLED")
    assert len(rec.questioner_prompts) == 1 and rec.ideator_calls == 1


def test_open_questions_are_asked_first(rec):
    reply, conv = respond(None, "@agent1abc vague temperature display", now=100)
    assert QUESTION in reply.text and "skip" in reply.text
    assert conv is not None and conv.questions == [QUESTION]
    assert conv.prompt == "vague temperature display" and conv.updated_at == 100
    assert rec.ideator_calls == 0  # stopped after the questioner


def test_answers_rerun_with_request_plus_answers(rec):
    _, conv = respond(None, "vague temperature display", now=0)
    reply, conv = respond(conv, "Indoors, in my bedroom", now=60)
    assert conv is None
    assert reply.text.startswith("# Circuit design: vague temperature display\n")
    assert "answered spec" in reply.text
    second = rec.questioner_prompts[-1]
    assert "Indoors, in my bedroom" in second and QUESTION in second


def test_never_asks_twice(rec, monkeypatch):
    """Even if the second spec still has open questions, the design is delivered."""
    monkeypatch.setattr(core, "ANSWERS_HEADER", "header-the-fake-never-matches")
    _, conv = respond(None, "vague temperature display", now=0)
    reply, conv = respond(conv, "no idea", now=60)
    assert conv is None and reply.text.startswith("# Circuit design")


def test_skip_uses_first_spec_without_rerunning_questioner(rec):
    _, conv = respond(None, "vague temperature display", now=0)
    reply, conv = respond(conv, "Just build it!", now=60)
    assert conv is None
    assert "first spec" in reply.text
    assert len(rec.questioner_prompts) == 1


def test_start_over(rec):
    _, conv = respond(None, "vague temperature display", now=0)
    reply, conv = respond(conv, "start over", now=60)
    assert reply.text == core.RESET_TEXT and conv is None


def test_expired_conversation_is_a_new_request(rec):
    _, conv = respond(None, "vague temperature display", now=0)
    later = core.CONVERSATION_TTL_S + 1
    reply, conv = respond(conv, "plant moisture alarm with a buzzer", now=later)
    assert reply.text.startswith("# Circuit design: plant moisture alarm with a buzzer")
    assert conv is None


def test_empty_message_keeps_conversation(rec):
    _, conv = respond(None, "vague temperature display", now=0)
    reply, kept = respond(conv, "@agent1abc", now=10)
    assert reply.text == core.HELP_TEXT and kept == conv


def test_errors_become_friendly_replies(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("network down")

    monkeypatch.setattr(pipeline, "run", boom)
    reply, conv = respond(None, "temperature display", now=0)
    assert reply.text.startswith("Sorry, something went wrong") and conv is None


def test_questions_come_with_a_card(rec):
    reply, conv = respond(None, "vague temperature display", now=0)
    assert "(Indoors / Outdoors)" in reply.text
    meta = reply.card
    assert meta["card_kind"] == "custom" and meta["card_protocol_version"] == "1"
    root = json.loads(meta["card_payload"])["root"]
    select = next(c for c in root["children"] if c.get("name") == "q1")
    assert [o["value"] for o in select["options"]] == OPTIONS


def test_card_submit_json_becomes_answers(rec):
    _, conv = respond(None, "vague temperature display", now=0)
    clicked = json.dumps({"q1": "Outdoors", "other": "battery", "action": core.CARD_SUBMIT})
    reply, conv = respond(conv, "@agent1abc " + clicked, now=10)
    assert conv is None and "answered spec" in reply.text
    second = rec.questioner_prompts[-1]
    assert f"{QUESTION} -> Outdoors" in second and "Also: battery" in second


def test_card_skip_click(rec):
    _, conv = respond(None, "vague temperature display", now=0)
    reply, conv = respond(conv, json.dumps({"q1": "", "action": core.CARD_SKIP}), now=10)
    assert conv is None and "first spec" in reply.text
    assert len(rec.questioner_prompts) == 1


def test_design_replies_have_no_card(rec):
    reply, _ = respond(None, "temperature display with an OLED", now=0)
    assert reply.card is None


def test_vague_request_rejected_by_review_still_asks(monkeypatch):
    """'something for my desk': spec has questions but no inputs/outputs -> ask, don't fail."""

    def questioner(state, feedback):
        spec = Spec(summary="unclear", power="USB 5V", open_questions=[QUESTION], source="LLM")
        return {
            "spec": spec,
            "assumptions": [],
            "choices": [QuestionChoices(question=QUESTION, options=OPTIONS)],
        }

    teams = (
        ("questioner", questioner),
        ("ideator", ideator_core.run),
        ("builder", builder_core.run),
    )
    real_run = pipeline.run
    monkeypatch.setattr(pipeline, "run", lambda *a, **k: real_run(*a, **{"teams": teams, **k}))
    reply, conv = respond(None, "something for my desk", now=0)
    assert conv is not None and QUESTION in reply.text and reply.card is not None


def test_rejected_without_questions_is_still_an_error(monkeypatch):
    def questioner(state, feedback):
        return {"spec": Spec(summary="unclear", power="USB 5V", source="LLM"), "assumptions": []}

    teams = (
        ("questioner", questioner),
        ("ideator", ideator_core.run),
        ("builder", builder_core.run),
    )
    real_run = pipeline.run
    monkeypatch.setattr(pipeline, "run", lambda *a, **k: real_run(*a, **{"teams": teams, **k}))
    reply, conv = respond(None, "something for my desk", now=0)
    assert conv is None and reply.text.startswith("Sorry, the design did not pass review")


# ------------------------------------------------------------ not a device request


@pytest.mark.parametrize(
    "text", ["hello", "Hi!", "hey there", "@agent1abc hello", "thanks", "What can you do?"]
)
def test_small_talk_asks_what_to_build_without_designing(rec, text):
    reply, conv = respond(None, text, now=5)
    assert reply.text.startswith(core.INTAKE_INTRO)
    assert core.INTAKE_QUESTIONS[0] in reply.text and reply.card is not None
    assert conv is not None and conv.kind == "intake" and conv.updated_at == 5
    assert rec.questioner_prompts == [] and rec.ideator_calls == 0


def test_intake_card_answers_start_a_design(rec):
    _, conv = respond(None, "hello", now=0)
    clicked = json.dumps(
        {"q1": "Sound an alarm", "q2": "Soil moisture", "other": "", "action": core.CARD_SUBMIT}
    )
    reply, conv = respond(conv, clicked, now=10)
    assert conv is None
    assert rec.questioner_prompts == ["Sound an alarm, sensing soil moisture"]
    assert reply.text.startswith("# Circuit design: Sound an alarm, sensing soil moisture")


def test_intake_own_words_start_a_design(rec):
    _, conv = respond(None, "hi", now=0)
    reply, conv = respond(conv, "temperature display with an OLED", now=10)
    assert conv is None and rec.questioner_prompts == ["temperature display with an OLED"]
    assert reply.text.startswith("# Circuit design: temperature display with an OLED")


def test_intake_answers_can_still_get_follow_up_questions(rec):
    _, conv = respond(None, "hello", now=0)
    reply, conv = respond(conv, "vague temperature display", now=10)
    assert conv is not None and conv.kind == "questions" and QUESTION in reply.text


def test_intake_more_small_talk_asks_again(rec):
    _, conv = respond(None, "hello", now=0)
    reply, conv2 = respond(conv, "thanks!", now=10)
    assert reply.text.startswith(core.INTAKE_INTRO)
    assert conv2 is not None and conv2.kind == "intake" and conv2.updated_at == 10
    assert rec.questioner_prompts == []


@pytest.mark.parametrize("text", ["skip", json.dumps({"q1": "", "action": core.CARD_SKIP})])
def test_intake_skip_designs_nothing(rec, text):
    _, conv = respond(None, "hello", now=0)
    reply, conv = respond(conv, text, now=10)
    assert reply.text == core.INTAKE_SKIP_TEXT and conv is None
    assert rec.questioner_prompts == [] and rec.ideator_calls == 0
