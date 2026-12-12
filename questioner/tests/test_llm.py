import json

import pytest

from questioner import core, llm
from shared.schemas import Issue, ProjectState, apply_result

GOOD = {
    "summary": "Shows room temperature on a small screen.",
    "power": "USB 5V",
    "inputs": ["temperature sensor"],
    "outputs": ["128x64 OLED display"],
    "requirements": ["Update the reading every second"],
    "open_questions": [],
    "assumptions": [{"text": "Celsius", "reason": "not specified"}],
}


def _state(prompt="temperature display with an OLED") -> ProjectState:
    return ProjectState(project_id="p", prompt=prompt, fixture_id="temp_oled")


class FakeLLM:
    """Returns queued replies and records the messages it was sent."""

    def __init__(self, *replies: str):
        self.replies = list(replies)
        self.calls: list[list[dict]] = []

    def __call__(self, messages):
        self.calls.append(messages)
        return self.replies.pop(0)


def test_valid_reply_becomes_llm_spec():
    fake = FakeLLM(json.dumps(GOOD))
    updates = llm.run(_state(), [], complete=fake)
    state = apply_result(_state(), core.TEAM, updates)
    spec = state.questioner.spec
    assert spec.source == "LLM" and spec.board == "arduino:avr:uno"
    assert spec.outputs == ["128x64 OLED display"]
    assert state.questioner.assumptions[0].text == "Celsius"
    assert "temperature display with an OLED" in fake.calls[0][1]["content"]


def test_code_fenced_reply_is_accepted():
    fake = FakeLLM("```json\n" + json.dumps(GOOD) + "\n```")
    assert llm.run(_state(), [], complete=fake)["spec"].summary == GOOD["summary"]


def test_bad_reply_is_retried_once():
    fake = FakeLLM("not json", json.dumps(GOOD))
    assert llm.run(_state(), [], complete=fake)["spec"].power == "USB 5V"
    assert len(fake.calls) == 2


def test_gives_up_after_two_bad_replies():
    fake = FakeLLM("not json", json.dumps({"summary": "missing fields"}))
    with pytest.raises(llm.LLMError, match="no valid spec"):
        llm.run(_state(), [], complete=fake)


@pytest.mark.parametrize(
    "reply",
    [
        "[1, 2]",
        json.dumps({**GOOD, "summary": ""}),
        json.dumps({**GOOD, "board": "esp32"}),
        json.dumps({**GOOD, "assumptions": [{"text": "x"}]}),
        json.dumps({**GOOD, "unexpected": 1}),
    ],
)
def test_parse_rejects_invalid(reply):
    with pytest.raises(core.SpecParseError):
        core.parse_response(reply)


def test_feedback_is_sent_on_retry():
    fake = FakeLLM(json.dumps(GOOD))
    issue = Issue(check="spec_complete", team="questioner", message="Spec lists no outputs.")
    llm.run(_state(), [issue], complete=fake)
    assert "Spec lists no outputs." in fake.calls[0][1]["content"]


def test_no_key_falls_back_to_fixture(monkeypatch):
    monkeypatch.setenv("ASI1_API_KEY", "")
    assert llm.run(_state(), [])["spec"].source == "FIXTURE"


def test_model_setting(monkeypatch):
    monkeypatch.setenv("ASI1_API_KEY", "k")
    monkeypatch.setenv("ASI1_MODEL", "")
    assert llm.settings() == ("k", "asi1-mini")
    monkeypatch.setenv("ASI1_MODEL", "asi1")
    assert llm.settings()[1] == "asi1"


def test_schema_is_strict():
    schema = core.SPEC_SCHEMA
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    item = schema["properties"]["assumptions"]["items"]
    assert item["additionalProperties"] is False and set(item["required"]) == {"text", "reason"}


def test_open_questions_carry_options():
    reply = {
        **GOOD,
        "open_questions": [
            {
                "question": "Trigger?",
                "options": ["Door", "Motion", "Door", " ", "Timer", "PIR", "X"],
            },
            {"question": "Colour?", "options": ["Red"]},
        ],
    }
    updates = core.parse_response(json.dumps(reply))
    assert updates["spec"].open_questions == ["Trigger?", "Colour?"]
    choices = updates["choices"]
    assert len(choices) == 1 and choices[0].question == "Trigger?"
    assert choices[0].options == ["Door", "Motion", "Timer", "PIR"]  # deduped, max 4


def test_open_question_schema_has_options():
    item = core.SPEC_SCHEMA["properties"]["open_questions"]["items"]
    assert item["additionalProperties"] is False
    assert set(item["required"]) == {"question", "options"}


def test_threshold_given():
    t = {"given": True, "value": 70, "unit": "%RH", "direction": "above", "reading": "humidity"}
    spec = core.parse_response(json.dumps({**GOOD, "threshold": t}))["spec"]
    assert spec.threshold.value == 70 and spec.threshold.unit == "%RH"
    assert spec.threshold.direction == "above" and spec.threshold.reading == "humidity"


@pytest.mark.parametrize(
    "t",
    [
        {"given": False, "value": 0, "unit": "x", "direction": "above", "reading": ""},
        None,
    ],
)
def test_threshold_not_given_is_none(t):
    reply = {**GOOD, "threshold": t} if t is not None else GOOD
    assert core.parse_response(json.dumps(reply))["spec"].threshold is None


def test_threshold_blank_reading_becomes_none():
    t = {"given": True, "value": 18, "unit": "C", "direction": "below", "reading": " "}
    assert (
        core.parse_response(json.dumps({**GOOD, "threshold": t}))["spec"].threshold.reading is None
    )


def test_threshold_schema_is_strict():
    t = core.SPEC_SCHEMA["properties"]["threshold"]
    assert t["additionalProperties"] is False and set(t["required"]) == set(t["properties"])
