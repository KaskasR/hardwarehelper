import pytest

from builder import core as builder_core
from ideator import core as ideator_core
from questioner import core as questioner_core
from reviewer import checks
from reviewer import core as reviewer_core
from shared.fixtures import FIXTURE_IDS
from shared.schemas import (
    BomLine,
    Firmware,
    PartChoice,
    PcbPart,
    ProjectState,
    PrototypePart,
    Spec,
    WiringRow,
    apply_result,
)


def _full_state(fid: str) -> ProjectState:
    s = ProjectState(project_id="p", prompt="x", fixture_id=fid)
    for team, core in (
        ("questioner", questioner_core),
        ("ideator", ideator_core),
        ("builder", builder_core),
    ):
        s = apply_result(s, team, core.run(s, []))
    return s


def _part(name: str, addr: str | None) -> PartChoice:
    return PartChoice(
        role="r", module_id="m", name=name, reason="why", i2c_address=addr, source="FIXTURE"
    )


def _row(pin: str, net: str, ref: str = "U2", signal: str = "digital") -> WiringRow:
    return WiringRow(
        net=net, board_pin=pin, part_ref=ref, part_pin="P", signal=signal, source="FIXTURE"
    )


def _with_wiring(rows: list[WiringRow], refs=("U2", "U3")) -> ProjectState:
    s = ProjectState(project_id="p", prompt="x")
    bom = [
        BomLine(
            ref=r,
            role="r",
            qty=1,
            prototype=PrototypePart(breakout_name="b"),
            pcb=PcbPart(chip="c"),
            source="FIXTURE",
        )
        for r in refs
    ]
    return apply_result(s, "builder", {"bom": bom, "wiring": rows})


def _messages(issues, severity="error"):
    return [i.message for i in issues if i.severity == severity]


@pytest.mark.parametrize("fid", FIXTURE_IDS)
def test_fixtures_pass_every_check(fid):
    state = _full_state(fid)
    for stage in reviewer_core.CHECKS_AFTER:
        assert reviewer_core.errors(reviewer_core.review(stage, state)) == []


# ---- spec_complete


def test_spec_missing():
    issues = checks.spec_complete(ProjectState(project_id="p", prompt="x"))
    assert issues[0].team == "questioner" and issues[0].severity == "error"


def test_spec_open_questions_warn():
    spec = Spec(
        summary="s", power="USB", outputs=["led"], open_questions=["which color?"], source="FIXTURE"
    )
    s = apply_result(ProjectState(project_id="p", prompt="x"), "questioner", {"spec": spec})
    issues = checks.spec_complete(s)
    assert [i.severity for i in issues] == ["warning"]


# ---- parts_valid: duplicate I2C addresses


def test_duplicate_i2c_address():
    s = apply_result(
        ProjectState(project_id="p", prompt="x"),
        "ideator",
        {"part_choices": [_part("A", "0x3C"), _part("B", "0x3c"), _part("C", None)]},
    )
    issues = checks.parts_valid(s)
    assert len(issues) == 1
    assert issues[0].team == "ideator" and "0x3c" in issues[0].message


def test_distinct_i2c_addresses_ok():
    s = apply_result(
        ProjectState(project_id="p", prompt="x"),
        "ideator",
        {"part_choices": [_part("A", "0x3C"), _part("B", "0x44")]},
    )
    assert checks.parts_valid(s) == []


# ---- wiring_valid: pin used twice


def test_pin_used_twice():
    issues = checks.wiring_valid(_with_wiring([_row("D8", "BUZZER"), _row("D8", "LED", "U3")]))
    assert any("D8 is used twice" in m for m in _messages(issues))


def test_sda_alias_conflicts_with_a4():
    rows = [_row("SDA", "SDA", signal="i2c_sda"), _row("A4", "MOISTURE", "U3", "analog")]
    assert any("A4 is used twice" in m for m in _messages(checks.wiring_valid(_with_wiring(rows))))


def test_shared_i2c_bus_and_rails_ok():
    rows = [
        _row("A4", "SDA", "U2", "i2c_sda"),
        _row("SDA", "SDA", "U3", "i2c_sda"),
        _row("GND", "GND", "U2", "ground"),
        _row("GND", "GND", "U3", "ground"),
        _row("5V", "5V", "U2", "power"),
        _row("5V", "5V", "U3", "power"),
    ]
    assert checks.wiring_valid(_with_wiring(rows)) == []


def test_unknown_pin_and_unknown_ref():
    issues = checks.wiring_valid(_with_wiring([_row("D99", "X"), _row("D2", "Y", "U9")]))
    msgs = " ".join(_messages(issues))
    assert "not an Arduino Uno pin" in msgs and "not in the BOM" in msgs


def test_serial_pins_warn():
    assert _messages(checks.wiring_valid(_with_wiring([_row("D0", "X")])), "warning")


# ---- firmware_valid


def _with_firmware(sketch: str, status: str = "ok") -> ProjectState:
    fw = Firmware(sketch_name="s", sketch=sketch, compile_status=status, source="FIXTURE")
    return apply_result(ProjectState(project_id="p", prompt="x"), "builder", {"firmware": fw})


def test_firmware_needs_setup_and_loop():
    assert len(_messages(checks.firmware_valid(_with_firmware("void setup() {}")))) == 1
    assert checks.firmware_valid(_with_firmware("void setup() {}\nvoid loop() {}")) == []


def test_firmware_compile_failed():
    issues = checks.firmware_valid(_with_firmware("void setup(){}\nvoid loop(){}", "failed"))
    assert any("failed to compile" in m for m in _messages(issues))
