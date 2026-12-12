"""The Builder changes its output when the Reviewer sends errors back (builder/retry.py).

Runs the real in-process pipeline (fixture Questioner/Ideator, no network). The compile
step is a stub: compiler outputs below are SYNTHETIC, not real arduino-cli output.
"""

import pytest

import pipeline
from builder import core as builder_core
from builder import retry
from ideator import llm as ideator_llm
from library.schema import load_board
from questioner import llm as questioner_llm
from shared.schemas import Issue, WiringRow

OLED = "temperature display with an OLED"
PLANT = "plant watering alarm with a soil moisture sensor"


def _teams(compile_stub):
    calls = []

    def builder(state, feedback):
        calls.append(feedback)
        updates = builder_core.run(state, feedback)
        fw = updates["firmware"]
        output = compile_stub(fw.sketch)
        status = "failed" if output else "ok"
        updates["firmware"] = fw.model_copy(
            update={"compile_status": status, "compiler_output": output}
        )
        return updates

    teams = (
        ("questioner", questioner_llm.run),
        ("ideator", ideator_llm.run),
        ("builder", builder),
    )
    return teams, calls


def _errors(state):
    return [i for i in state.reviewer.issues if i.severity == "error"]


def test_compile_error_naming_a_part_drops_its_snippet():
    def compile_stub(sketch):
        if "u3_sht31" in sketch:
            return "error: 'u3_sht31' was not declared in this scope"
        return ""

    teams, calls = _teams(compile_stub)
    state = pipeline.run(OLED, teams=teams)
    fw = state.builder.firmware
    assert len(calls) == 2 and calls[1][0].check == "firmware_valid"
    assert fw.compile_status == "ok"
    assert f"{retry.DROP_MARKER}sht31 " in fw.sketch
    assert "u2_display" in fw.sketch  # the OLED snippet stays
    assert not _errors(state)


def test_error_line_number_points_at_the_part():
    """No part name in the message: the sketch line it points at names the part."""

    def compile_stub(sketch):
        lines = sketch.splitlines()
        for n, line in enumerate(lines, 1):
            if "u2_display.begin" in line:
                return f"/tmp/circuit/circuit.ino:{n}:9: error: no matching function for call"
        return ""

    teams, calls = _teams(compile_stub)
    state = pipeline.run(OLED, teams=teams)
    assert len(calls) == 2
    assert f"{retry.DROP_MARKER}ssd1306_oled " in state.builder.firmware.sketch
    assert "u3_sht31" in state.builder.firmware.sketch


def test_missing_header_blames_the_module_that_includes_it():
    def compile_stub(sketch):
        if "#include <Adafruit_SSD1306.h>" in sketch:
            return "circuit.ino:6:10: fatal error: Adafruit_SSD1306.h: No such file or directory"
        return ""

    teams, _ = _teams(compile_stub)
    state = pipeline.run(OLED, teams=teams)
    assert f"{retry.DROP_MARKER}ssd1306_oled " in state.builder.firmware.sketch
    assert state.builder.firmware.compile_status == "ok"


def test_second_failure_with_no_new_blame_drops_every_snippet():
    """Retry 1 drops the named part; retry 2 can't blame anyone new, so drops all."""

    def compile_stub(sketch):
        if "u3_sht31" in sketch:
            return "error: 'u3_sht31' was not declared in this scope"
        if "u2_display" in sketch:
            return "collect2: error: ld returned 1 exit status"
        return ""

    teams, calls = _teams(compile_stub)
    state = pipeline.run(OLED, teams=teams)
    sketch = state.builder.firmware.sketch
    assert len(calls) == 3
    assert f"{retry.DROP_MARKER}sht31 " in sketch
    assert f"{retry.DROP_MARKER}ssd1306_oled " in sketch
    assert state.builder.firmware.compile_status == "ok"
    assert "void setup()" in sketch and "void loop()" in sketch


def test_compile_that_never_works_still_fails_after_retries():
    teams, calls = _teams(lambda sketch: "error: something is broken")
    with pytest.raises(pipeline.PipelineFailed) as exc:
        pipeline.run(OLED, teams=teams)
    assert len(calls) == 1 + pipeline.MAX_RETRIES
    sketch = exc.value.state.builder.firmware.sketch
    assert sketch.count(retry.DROP_MARKER) == 2  # both snippets were dropped by then


def test_first_build_ignores_markers_from_an_older_run():
    teams, _ = _teams(lambda sketch: "error: x" if "u3_sht31" in sketch else "")
    state = pipeline.run(OLED, teams=teams)
    assert retry.DROP_MARKER in state.builder.firmware.sketch
    fresh = builder_core.run(state, [])["firmware"]
    assert retry.DROP_MARKER not in fresh.sketch


def test_pin_conflict_is_reassigned(monkeypatch):
    """assign_wiring (stubbed) puts the buzzer on the soil sensor's A0: the Reviewer
    rejects it, and the retry moves the buzzer to a free digital pin."""
    real = builder_core.assign_wiring

    def clashing(*args):
        rows = real(*args)
        return [r.model_copy(update={"board_pin": "A0"}) if r.net == "BZ1_I/O" else r for r in rows]

    monkeypatch.setattr(builder_core, "assign_wiring", clashing)
    teams, calls = _teams(lambda sketch: "")
    state = pipeline.run(PLANT, teams=teams)
    assert len(calls) == 2
    assert any(i.check == "wiring_valid" and i.ref == "A0" for i in calls[1])
    pins = {w.net: w.board_pin for w in state.builder.wiring}
    assert pins["U2_AOUT"] == "A0"
    assert pins["BZ1_I/O"] not in {"A0", "D0", "D1"}
    assert f"BZ1_I_O_PIN = {pins['BZ1_I/O'][1:]};" in state.builder.firmware.sketch
    assert not _errors(state)


# ---------------------------------------------------------------- reassign_pins units


def _row(pin, ref, part_pin, signal, net):
    return WiringRow(
        board_pin=pin, part_ref=ref, part_pin=part_pin, signal=signal, net=net, source="LIBRARY"
    )


def test_incapable_pin_moves_to_a_capable_free_one():
    board = load_board()
    wiring = [
        _row("A0", "U2", "AOUT", "analog", "U2_AOUT"),
        _row("D5", "U3", "OUT", "analog", "U3_OUT"),
    ]
    issue = Issue(check="pins_capable", team="builder", ref="D5", message="analog on D5")
    moved = retry.reassign_pins(wiring, [issue], board)
    assert [w.board_pin for w in moved] == ["A0", "A1"]


def test_analog_reassignment_skips_i2c_pins_when_i2c_is_used():
    board = load_board()
    wiring = [_row(f"A{i}", f"U{i}", "AOUT", "analog", f"U{i}_AOUT") for i in range(4)]
    wiring += [
        _row("A4", "U9", "SDA", "i2c_sda", "SDA"),
        _row("A5", "U9", "SCL", "i2c_scl", "SCL"),
        _row("A0", "U8", "AOUT", "analog", "U8_AOUT"),
    ]
    issue = Issue(check="wiring_valid", team="builder", ref="A0", message="Pin A0 is used twice")
    moved = retry.reassign_pins(wiring, [issue], board)
    assert moved[-1].board_pin == "A0"  # no free analog pin: left alone
    assert moved[:-1] == wiring[:-1]


def test_no_pin_feedback_leaves_wiring_untouched():
    board = load_board()
    wiring = [_row("D2", "BZ1", "I/O", "digital", "BZ1_I/O")]
    issue = Issue(check="parts_powered", team="builder", ref="BZ1", message="no power")
    assert retry.reassign_pins(wiring, [issue], board) is wiring
