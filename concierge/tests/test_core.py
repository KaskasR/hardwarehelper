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
