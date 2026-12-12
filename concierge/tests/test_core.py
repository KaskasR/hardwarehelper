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


def test_banner_reflects_live_spec():
    from shared.schemas import Spec, apply_result

    state = core.new_project("temperature display", project_id="p")
    assert "Demo data for everything" in core.render_package(state)
    spec = Spec(summary="s", power="USB", source="LLM")
    state = apply_result(state, "questioner", {"spec": spec})
    assert "Demo data for parts, wiring and firmware" in core.render_package(state)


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
