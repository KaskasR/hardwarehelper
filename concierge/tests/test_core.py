import pytest

from concierge import core


@pytest.mark.parametrize(
    "prompt,expected",
    [
        ("temperature display with an OLED screen", "temp_oled"),
        ("temperature display with an OLED", "temp_oled"),
        ("plant moisture alarm with a buzzer", "plant_alarm"),
        ("something completely different", "temp_oled"),
    ],
)
def test_pick_fixture(prompt, expected):
    assert core.pick_fixture(prompt) == expected


def test_new_project():
    s = core.new_project("plant alarm", project_id="abc")
    assert s.project_id == "abc" and s.fixture_id == "plant_alarm"


def test_render_empty_state():
    assert core.render_package(core.new_project("x")).startswith("# Circuit design: x")


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("@agent1qdzf temperature display with an OLED", "temperature display with an OLED"),
        ("  @a @b   plant alarm  ", "plant alarm"),
        ("plant alarm", "plant alarm"),
        ("email me@example.com later", "email me@example.com later"),
        ("@agent1qdzf", ""),
        ("", ""),
    ],
)
def test_clean_prompt(raw, expected):
    assert core.clean_prompt(raw) == expected


def test_banner_only_for_fixture_data():
    from questioner import core as questioner_core
    from shared.schemas import Spec, apply_result

    state = core.new_project("temperature display", project_id="p")
    assert "Demo data" not in core.render_package(state)  # nothing designed yet

    fixture = apply_result(state, "questioner", questioner_core.run(state, []))
    assert core.demo_sections(fixture) == ["spec"]
    assert "Demo data (canned, not designed for you): spec." in core.render_package(fixture)

    live = apply_result(state, "questioner", {"spec": Spec(summary="s", power="USB", source="LLM")})
    assert core.demo_sections(live) == []
    assert "Demo data" not in core.render_package(live)


@pytest.mark.parametrize("text", ["skip", "Skip.", "just build it!", "You decide", "idk"])
def test_wants_skip(text):
    assert core.wants_skip(text)


@pytest.mark.parametrize("text", ["indoors please", "skip the buzzer, use an LED", ""])
def test_not_skip(text):
    assert not core.wants_skip(text)


def test_wants_reset():
    assert core.wants_reset("Start over") and not core.wants_reset("start over with a fan")


def test_merge_answers_keeps_request_as_title():
    merged = core.merge_answers("plant alarm", ["Indoor?"], "yes")
    assert merged.splitlines()[0] == "plant alarm"
    assert "Indoor?" in merged and "yes" in merged and core.ANSWERS_HEADER in merged
    state = core.new_project(merged, project_id="p")
    assert core.render_package(state).startswith("# Circuit design: plant alarm\n")


def test_format_questions_numbers_them():
    text = core.format_questions(["A?", "B?"])
    assert "1. A?" in text and "2. B?" in text


def test_conversation_expiry():
    conv = core.Conversation(prompt="p", questions=["q"], state={}, updated_at=0)
    assert not core.is_expired(conv, core.CONVERSATION_TTL_S)
    assert core.is_expired(conv, core.CONVERSATION_TTL_S + 1)


# ---- interactive card


def _walk(node):
    yield node
    for child in node.get("children", []):
        yield from _walk(child)


def _depth(node, level=1):
    return max([level] + [_depth(c, level + 1) for c in node.get("children", [])])


def test_question_card_follows_documented_format():
    from shared.schemas import QuestionChoices

    qs = ["What triggers it?", "Sound or light?", "Anything about size?"]
    choices = [
        QuestionChoices(question=qs[0], options=["Door", "Motion", "Timer"]),
        QuestionChoices(question=qs[1], options=["Sound", "Light"]),
    ]
    payload = core.question_card(qs, choices)
    assert set(payload) == {"root"}
    root = payload["root"]
    assert root["type"] == "section" and root["children"]
    assert _depth(root) <= 8
    nodes = list(_walk(root))
    allowed = {"section", "group", "text", "heading", "input", "button"}
    assert {n["type"] for n in nodes} <= allowed
    inputs = {n["name"]: n for n in nodes if n["type"] == "input"}
    assert inputs["q1"]["kind"] == "select" and len(inputs["q1"]["options"]) == 3
    assert all(set(o) == {"value", "label"} for o in inputs["q1"]["options"])
    assert inputs["q3"]["kind"] == "text"  # no options -> free text
    assert "other" in inputs
    buttons = {n["label"]: n for n in nodes if n["type"] == "button"}
    assert buttons["Skip"]["action"]["bypass_required_validation"] is True
    assert buttons["Design it"]["primary"] is True
    for b in buttons.values():
        assert "selection" in b["action"] and b["action"]["selection"]["action"]
    for group in (n for n in nodes if n["type"] == "group"):
        assert group["direction"] in ("row", "column") and group.get("gap", 1) >= 1


def test_card_metadata_values_are_strings():
    meta = core.card_metadata(core.question_card(["Q?"]))
    assert all(isinstance(v, str) for v in meta.values())
    assert meta["requires_card_interaction"] == "true"
    import json as _json

    assert "root" in _json.loads(meta["card_payload"])


def test_read_card_reply():
    qs = ["A?", "B?"]
    submit = '{"q1": "yes", "q2": "", "other": "", "action": "submit_answers"}'
    assert core.read_card_reply(submit, qs) == ("answers", "A? -> yes")
    assert core.read_card_reply('{"action": "skip_questions"}', qs) == ("skip", "")
    empty = '{"q1": "", "action": "submit_answers"}'
    assert core.read_card_reply(empty, qs) == ("skip", "")
    prose = "The user chose submit_answers with q1 yes."
    assert core.read_card_reply(prose, qs) == ("answers", prose)
    assert core.read_card_reply("The user picked skip_questions.", qs) == ("skip", "")
    assert core.read_card_reply("indoors please", qs) is None
    assert core.read_card_reply('{"unrelated": 1}', qs) is None


def test_uncovered_section():
    from shared.schemas import apply_result

    state = core.new_project("plant alarm", project_id="p")
    assert "Not covered by the parts library" not in core.render_package(state)
    state = apply_result(state, "ideator", {"uncovered": ["soil moisture sensor"]})
    text = core.render_package(state)
    assert "## Not covered by the parts library yet" in text
    assert "- soil moisture sensor" in text


def test_renders_trigger_and_firmware_notes():
    from shared.schemas import Firmware, Spec, Threshold, apply_result

    state = core.new_project("humidity alarm", project_id="p")
    spec = Spec(
        summary="s",
        power="USB",
        source="LLM",
        threshold=Threshold(value=70, unit="%RH", direction="above", reading="humidity"),
    )
    state = apply_result(state, "questioner", {"spec": spec})
    fw = Firmware(
        sketch_name="s",
        sketch="void setup(){}\nvoid loop(){}",
        source="LIBRARY",
        notes=["Calibrate the sensor first."],
    )
    state = apply_result(state, "builder", {"firmware": fw})
    text = core.render_package(state)
    assert "- Trigger: humidity above 70 %RH" in text
    assert "## Before you upload\n- Calibrate the sensor first." in text


@pytest.mark.parametrize(
    "text",
    ["hello", "Hello!!", "hey there", "good morning", "thank you", "who are you?", "help", ""],
)
def test_not_device_requests(text):
    assert not core.is_device_request(text)


@pytest.mark.parametrize(
    "text",
    [
        "temperature display with an OLED",
        "hello, I want a plant moisture alarm",
        "an alarm",
        "hello world on an oled",
        "motion-activated relay",
    ],
)
def test_device_requests(text):
    assert core.is_device_request(text)


def test_intake_prompt():
    q1, q2 = core.INTAKE_QUESTIONS
    assert core.intake_prompt(f"{q1} -> Sound an alarm; {q2} -> Motion") == (
        "Sound an alarm, sensing motion"
    )
    assert core.intake_prompt(f"{q2} -> Distance; Also: battery") == "Sense distance (battery)"
    assert core.intake_prompt("Also: a night light") == "a night light"
    assert core.intake_prompt("") == ""


def test_old_stored_conversations_still_load():
    conv = core.Conversation.model_validate(
        {"prompt": "p", "questions": ["q"], "state": {}, "updated_at": 1.0}
    )
    assert conv.kind == "questions"
