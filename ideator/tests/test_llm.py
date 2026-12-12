import json

import pytest

import pipeline
from ideator import core, llm
from library.schema import load_all
from shared.schemas import Issue, ProjectState, Spec, apply_result

MODULES = load_all()

PART_OLED = {
    "role": "display",
    "module_id": "ssd1306_oled",
    "suitable": True,
    "reason": "Small I2C screen, two signal wires.",
    "alternatives": [{"name": "16x2 character LCD", "why_not": "Cannot draw graphics."}],
    "i2c_address": "0x3C",
}
PART_SHT = {
    "role": "temperature sensor",
    "module_id": "sht31",
    "suitable": True,
    "reason": "I2C sensor on the same bus as the display.",
    "alternatives": [],
    "i2c_address": "",
}
IDEAS = [
    {"title": "Min/max memory", "description": "Show the extremes.", "extra_parts": []},
    {"title": "Comfort alarm", "description": "Beep outside a range.", "extra_parts": ["buzzer"]},
]
GOOD = {"part_choices": [PART_OLED, PART_SHT], "feature_ideas": IDEAS, "uncovered": []}


def _reply(**changes) -> str:
    return json.dumps({**GOOD, **changes})


def _state() -> ProjectState:
    spec = Spec(
        summary="Shows room temperature on a small screen.",
        power="USB 5V",
        inputs=["temperature sensor"],
        outputs=["128x64 OLED display"],
        requirements=["Update the reading every second"],
        source="LLM",
    )
    state = ProjectState(project_id="p", prompt="temperature display with an OLED")
    return apply_result(state, "questioner", {"spec": spec})


class FakeLLM:
    """Returns queued replies and records the messages it was sent."""

    def __init__(self, *replies: str):
        self.replies = list(replies)
        self.calls: list[list[dict]] = []

    def __call__(self, messages):
        self.calls.append(messages)
        return self.replies.pop(0)


def test_valid_reply_becomes_llm_choices():
    fake = FakeLLM(_reply())
    state = apply_result(_state(), core.TEAM, llm.run(_state(), [], complete=fake))
    oled, sht = state.ideator.part_choices
    assert (oled.module_id, oled.i2c_address, oled.source) == ("ssd1306_oled", "0x3C", "LLM")
    assert oled.name == MODULES["ssd1306_oled"].name  # name comes from the library
    assert oled.alternatives[0].why_not == "Cannot draw graphics."
    assert sht.i2c_address == "0x44"  # only cited address, filled in
    assert [i.title for i in state.ideator.feature_ideas] == ["Min/max memory", "Comfort alarm"]
    system, user = fake.calls[0]
    assert "ssd1306_oled" in system["content"] and "sht31" in system["content"]
    assert "temperature sensor" in user["content"]


def test_code_fenced_reply_is_accepted():
    fake = FakeLLM("```json\n" + _reply() + "\n```")
    assert len(llm.run(_state(), [], complete=fake)["part_choices"]) == 2


def test_uncovered_items_go_to_their_own_field():
    fake = FakeLLM(_reply(uncovered=["soil moisture sensor", "soil moisture sensor"]))
    state = apply_result(_state(), core.TEAM, llm.run(_state(), [], complete=fake))
    assert state.ideator.uncovered == ["soil moisture sensor"]  # deduped
    assert len(state.ideator.feature_ideas) == 2  # no fake idea added


def test_no_parts_is_allowed_only_when_uncovered():
    updates = core.parse_response(_reply(part_choices=[], uncovered=["buzzer"]), MODULES)
    assert updates["part_choices"] == []
    assert updates["uncovered"] == ["buzzer"]


def test_unsuitable_choice_is_dropped_and_reported():
    alarm = {**PART_OLED, "role": "audible alarm", "suitable": False}
    reply = _reply(part_choices=[PART_SHT, alarm], uncovered=["audible alarm"])
    updates = core.parse_response(reply, MODULES)
    assert [p.module_id for p in updates["part_choices"]] == ["sht31"]
    assert updates["uncovered"] == ["audible alarm"]


def test_bad_reply_is_retried_once():
    fake = FakeLLM("not json", _reply())
    assert llm.run(_state(), [], complete=fake)["part_choices"]
    assert len(fake.calls) == 2


def test_retry_tells_the_llm_what_was_wrong():
    fake = FakeLLM(_reply(part_choices=[{**PART_OLED, "module_id": "esp32"}]), _reply())
    llm.run(_state(), [], complete=fake)
    retry = fake.calls[1]
    assert retry[-2]["role"] == "assistant" and "esp32" in retry[-1]["content"]


def test_empty_address_defaults_to_first_cited():
    reply = _reply(part_choices=[{**PART_OLED, "i2c_address": ""}])
    assert core.parse_response(reply, MODULES)["part_choices"][0].i2c_address == "0x3C"


def test_gives_up_after_two_bad_replies():
    fake = FakeLLM("not json", _reply(part_choices=[{**PART_OLED, "module_id": "esp32"}]))
    with pytest.raises(llm.LLMError, match="no valid part choices"):
        llm.run(_state(), [], complete=fake)


@pytest.mark.parametrize(
    "reply",
    [
        "[1, 2]",
        _reply(part_choices=[]),
        _reply(part_choices=[{**PART_OLED, "module_id": "made_up_sensor"}]),
        _reply(part_choices=[{**PART_OLED, "i2c_address": "0x50"}]),
        _reply(part_choices=[{**PART_SHT, "module_id": "ssd1306_oled", "i2c_address": "0x44"}]),
        _reply(part_choices=[{**PART_OLED, "reason": ""}]),
        _reply(part_choices=[{k: v for k, v in PART_OLED.items() if k != "role"}]),
        _reply(feature_ideas=IDEAS[:1]),
        _reply(feature_ideas=IDEAS * 2),
        _reply(feature_ideas=[{**IDEAS[0], "price": 3}, IDEAS[1]]),
        _reply(unexpected=1),
        _reply(part_choices=[{k: v for k, v in PART_OLED.items() if k != "suitable"}]),
    ],
)
def test_parse_rejects_invalid(reply):
    with pytest.raises(core.IdeasParseError):
        core.parse_response(reply, MODULES)


def test_address_matching_is_case_insensitive():
    reply = _reply(part_choices=[{**PART_OLED, "i2c_address": "0x3d"}])
    assert core.parse_response(reply, MODULES)["part_choices"][0].i2c_address == "0x3D"


def test_feedback_and_previous_choices_are_sent_on_retry():
    first = apply_result(_state(), core.TEAM, llm.run(_state(), [], complete=FakeLLM(_reply())))
    issue = Issue(check="parts_valid", team="ideator", message="Duplicate I2C address 0x3c.")
    fake = FakeLLM(_reply())
    llm.run(first, [issue], complete=fake)
    user = fake.calls[0][1]["content"]
    assert "Duplicate I2C address 0x3c." in user
    assert '"module_id": "ssd1306_oled"' in user


def test_no_key_falls_back_to_fixture(monkeypatch):
    monkeypatch.setenv("ASI1_API_KEY", "")
    state = ProjectState(project_id="p", prompt="x", fixture_id="temp_oled")
    assert llm.run(state, [])["part_choices"][0].source == "FIXTURE"


def test_schema_is_strict_and_limited_to_library():
    schema = core.ideas_schema(list(MODULES))

    def check(obj):
        if obj.get("type") == "object":
            assert obj["additionalProperties"] is False
            assert set(obj["required"]) == set(obj["properties"])
            for child in obj["properties"].values():
                check(child)
        elif obj.get("type") == "array":
            check(obj["items"])

    check(schema)
    part = schema["properties"]["part_choices"]["items"]
    assert part["properties"]["module_id"]["enum"] == sorted(MODULES)


def test_catalog_lists_every_module_with_addresses():
    text = core.catalog_text(MODULES)
    for mid in MODULES:
        assert f"- {mid}:" in text
    assert "0x3C, 0x3D" in text


def test_pipeline_runs_with_fake_llm(monkeypatch):
    fake = FakeLLM(_reply())
    teams = [
        ("questioner", pipeline.DEFAULT_TEAMS[0][1]),
        ("ideator", lambda s, f: llm.run(s, f, complete=fake)),
        ("builder", pipeline.DEFAULT_TEAMS[2][1]),
    ]
    state = pipeline.run("temperature display with an OLED", teams=teams)
    assert [p.source for p in state.ideator.part_choices] == ["LLM", "LLM"]


def test_uncovered_dedupe_ignores_case_and_spacing():
    fake = FakeLLM(_reply(uncovered=["Real-time clock", "real-time  clock ", "Motor driver"]))
    state = apply_result(_state(), core.TEAM, llm.run(_state(), [], complete=fake))
    assert state.ideator.uncovered == ["Real-time clock", "Motor driver"]
