import pytest

from builder import core as builder_core
from ideator import core as ideator_core
from library.schema import Module
from questioner import core as questioner_core
from reviewer import checks
from reviewer import core as reviewer_core
from shared.fixtures import FIXTURE_IDS, load_json
from shared.schemas import (
    BomLine,
    Firmware,
    PartChoice,
    PcbPart,
    ProjectState,
    PrototypePart,
    Spec,
    Threshold,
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


# ---- helpers for library-aware checks


def _bom_line(ref: str, role: str) -> BomLine:
    return BomLine(
        ref=ref,
        role=role,
        qty=1,
        prototype=PrototypePart(breakout_name="b"),
        pcb=PcbPart(chip="c"),
        source="FIXTURE",
    )


def _wire(ref: str, part_pin: str, board_pin: str, signal: str) -> WiringRow:
    return WiringRow(
        net=board_pin,
        board_pin=board_pin,
        part_ref=ref,
        part_pin=part_pin,
        signal=signal,
        source="FIXTURE",
    )


def _choice(role: str, module_id: str) -> PartChoice:
    return PartChoice(role=role, module_id=module_id, name=module_id, reason="why", source="LLM")


def _buzzer_state(rows: list[WiringRow], sketch: str = "", libraries=()) -> ProjectState:
    s = ProjectState(project_id="p", prompt="x")
    s = apply_result(s, "ideator", {"part_choices": [_choice("alarm", "active_buzzer")]})
    fw = Firmware(sketch_name="s", sketch=sketch, libraries=list(libraries), source="LLM")
    bom = [_bom_line("U1", "microcontroller board"), _bom_line("BZ1", "alarm")]
    return apply_result(s, "builder", {"bom": bom, "wiring": rows, "firmware": fw})


BUZZER_ROWS = [
    _wire("BZ1", "VCC", "5V", "power"),
    _wire("BZ1", "GND", "GND", "ground"),
    _wire("BZ1", "I/O", "D8", "digital"),
]


# ---- parts_in_library


def test_parts_in_library_ok():
    s = apply_result(
        ProjectState(project_id="p", prompt="x"),
        "ideator",
        {"part_choices": [_choice("display", "ssd1306_oled")]},
    )
    assert checks.parts_in_library(s) == []


def test_parts_in_library_unknown_module():
    s = apply_result(
        ProjectState(project_id="p", prompt="x"),
        "ideator",
        {"part_choices": [_choice("display", "made_up_lcd")]},
    )
    issues = checks.parts_in_library(s)
    assert len(issues) == 1
    assert issues[0].team == "ideator" and issues[0].severity == "error"
    assert issues[0].ref == "made_up_lcd"


# ---- parts_powered


def test_parts_powered_ok_and_board_skipped():
    assert checks.parts_powered(_buzzer_state(BUZZER_ROWS)) == []


def test_parts_powered_missing_ground():
    rows = [r for r in BUZZER_ROWS if r.signal != "ground"]
    issues = checks.parts_powered(_buzzer_state(rows))
    assert [(i.ref, i.team) for i in issues] == [("BZ1", "builder")]
    assert "ground" in issues[0].message and "power" not in issues[0].message


# ---- pins_capable


def test_pins_capable_ok_with_aliases():
    rows = [
        _row("SDA", "SDA", signal="i2c_sda"),
        _row("A5", "SCL", signal="i2c_scl"),
        _row("A0", "M", signal="analog"),
        _row("D9", "LED", signal="pwm"),
        _row("D2", "BTN", signal="digital"),
    ]
    assert checks.pins_capable(_with_wiring(rows)) == []


def test_pins_capable_wrong_pins():
    rows = [
        _row("D2", "SDA", signal="i2c_sda"),
        _row("SDA", "SCL", signal="i2c_scl"),
        _row("D7", "M", signal="analog"),
        _row("D8", "LED", signal="pwm"),
    ]
    issues = checks.pins_capable(_with_wiring(rows))
    assert sorted(i.ref for i in issues) == ["D2", "D7", "D8", "SDA"]
    assert all(i.severity == "error" and i.team == "builder" for i in issues)


# ---- module_pins_wired


def test_module_pins_wired_ok():
    assert checks.module_pins_wired(_buzzer_state(BUZZER_ROWS)) == []


def test_module_pins_wired_missing_signal_pin():
    rows = [r for r in BUZZER_ROWS if r.part_pin != "I/O"]
    issues = checks.module_pins_wired(_buzzer_state(rows))
    assert len(issues) == 1 and issues[0].ref == "BZ1" and "I/O" in issues[0].message


def test_module_pins_wired_skips_unmapped_lines():
    s = _buzzer_state([])
    s = apply_result(s, "ideator", {"part_choices": [_choice("something else", "active_buzzer")]})
    assert checks.module_pins_wired(s) == []


# ---- SPI / UART / OneWire (synthetic module: SYNTHETIC test data, not a real part)


SYNTH = Module.model_validate(
    {
        "id": "synthetic_bus_part",
        "name": "Synthetic bus part",
        "category": "sensor",
        "breakout": {"name": "SYNTHETIC", "buy_link": "TODO"},
        "chip": "SYNTHETIC",
        "lcsc": "C_TODO",
        "jlcpcb_class": "TODO",
        "arduino_library": None,
        "interface": "spi",
        "logic_voltage": "TODO",
        "pinout": [
            {"pin": "VCC", "function": "power"},
            {"pin": "GND", "function": "ground"},
            {"pin": "DIN", "function": "spi", "role": "mosi"},
            {"pin": "DOUT", "function": "spi", "role": "miso"},
            {"pin": "CLK", "function": "spi", "role": "sck"},
            {"pin": "CS", "function": "spi", "role": "cs"},
            {"pin": "RXD", "function": "uart", "role": "rx"},
            {"pin": "TXD", "function": "uart", "role": "tx"},
            {"pin": "DQ", "function": "onewire", "role": "data"},
        ],
        "datasheet": {"path": "TODO", "url": "TODO"},
    }
)

SYNTH_ROWS = [
    _wire("U2", "VCC", "5V", "power"),
    _wire("U2", "GND", "GND", "ground"),
    _wire("U2", "DIN", "D11", "spi"),
    _wire("U2", "DOUT", "D12", "spi"),
    _wire("U2", "CLK", "D13", "spi"),
    _wire("U2", "CS", "D7", "spi"),
    _wire("U2", "RXD", "D2", "uart"),
    _wire("U2", "TXD", "D3", "uart"),
    _wire("U2", "DQ", "D4", "onewire"),
]


@pytest.fixture
def synth(monkeypatch):
    modules = {**checks._modules(), SYNTH.id: SYNTH}
    monkeypatch.setattr(checks, "_modules", lambda: modules)


def _synth_state(rows: list[WiringRow]) -> ProjectState:
    s = ProjectState(project_id="p", prompt="x")
    s = apply_result(s, "ideator", {"part_choices": [_choice("bus", SYNTH.id)]})
    bom = [_bom_line("U1", "microcontroller board"), _bom_line("U2", "bus")]
    return apply_result(s, "builder", {"bom": bom, "wiring": rows})


def _moved(part_pin: str, board_pin: str) -> list[WiringRow]:
    return [
        r.model_copy(update={"board_pin": board_pin}) if r.part_pin == part_pin else r
        for r in SYNTH_ROWS
    ]


def test_module_pins_wired_bus_pins_ok(synth):
    assert checks.module_pins_wired(_synth_state(SYNTH_ROWS)) == []


@pytest.mark.parametrize("missing", ["CS", "DIN", "TXD", "DQ"])
def test_module_pins_wired_flags_missing_bus_pin(synth, missing):
    rows = [r for r in SYNTH_ROWS if r.part_pin != missing]
    issues = checks.module_pins_wired(_synth_state(rows))
    assert len(issues) == 1 and issues[0].ref == "U2" and f"pin {missing} " in issues[0].message


def test_pins_capable_bus_ok(synth):
    assert checks.pins_capable(_synth_state(SYNTH_ROWS)) == []


@pytest.mark.parametrize(
    ("part_pin", "board_pin"),
    [("DIN", "D7"), ("CLK", "D11"), ("CS", "D0"), ("RXD", "D1"), ("DQ", "A0")],
)
def test_pins_capable_bus_wrong_pin(synth, part_pin, board_pin):
    rows = [r for r in _moved(part_pin, board_pin) if r.part_pin in (part_pin, "VCC")]
    issues = checks.pins_capable(_synth_state(rows))
    assert [(i.ref, i.severity, i.team) for i in issues] == [(board_pin, "error", "builder")]
    assert f"U2.{part_pin} is a " in issues[0].message


def test_pins_capable_spi_role_from_net_when_module_unknown():
    rows = [
        _row("D11", "MOSI", signal="spi"),
        _row("D12", "MISO", signal="spi"),
        _row("D13", "SCK", signal="spi"),
        _row("D8", "U2_CS", signal="spi"),
    ]
    assert checks.pins_capable(_with_wiring(rows)) == []
    bad = [_row("D7", "MOSI", signal="spi"), _row("D1", "U2_CS", signal="spi")]
    issues = checks.pins_capable(_with_wiring(bad))
    assert sorted(i.ref for i in issues) == ["D1", "D7"]
    assert any("spi mosi" in i.message for i in issues)
    assert any("spi cs" in i.message for i in issues)


def test_shared_spi_bus_ok():
    rows = [
        _row("D11", "MOSI", "U2", "spi"),
        _row("D11", "MOSI", "U3", "spi"),
        _row("D13", "SCK", "U2", "spi"),
        _row("D13", "SCK", "U3", "spi"),
        _row("D7", "U2_CS", "U2", "spi"),
        _row("D8", "U3_CS", "U3", "spi"),
    ]
    assert checks.wiring_valid(_with_wiring(rows)) == []


def test_shared_cs_pin_is_error():
    rows = [_row("D7", "U2_CS", "U2", "spi"), _row("D7", "U3_CS", "U3", "spi")]
    assert any("D7 is used twice" in m for m in _messages(checks.wiring_valid(_with_wiring(rows))))


def test_uart_and_onewire_on_one_pin_is_error():
    rows = [_row("D4", "U2_TXD", "U2", "uart"), _row("D4", "U3_DQ", "U3", "onewire")]
    assert any("D4 is used twice" in m for m in _messages(checks.wiring_valid(_with_wiring(rows))))


# ---- libraries_pinned


def test_libraries_pinned_ok():
    s = _buzzer_state(BUZZER_ROWS, libraries=["Adafruit SSD1306@2.5.18"])
    assert checks.libraries_pinned(s) == []


def test_libraries_pinned_unpinned_version():
    s = _buzzer_state(BUZZER_ROWS, libraries=["Adafruit SSD1306@9.9.9", "Servo"])
    issues = checks.libraries_pinned(s)
    assert sorted(i.ref for i in issues) == ["Adafruit SSD1306@9.9.9", "Servo"]


# ---- logic_voltage_unverified


def _with_logic_voltage(monkeypatch, value: str) -> None:
    """Pin the buzzer's logic_voltage so the test doesn't depend on library contents."""
    real = checks._modules()
    buzzer = real["active_buzzer"].model_copy(update={"logic_voltage": value})
    monkeypatch.setattr(checks, "_modules", lambda: {**real, "active_buzzer": buzzer})


@pytest.mark.parametrize("value", ["TODO", "5V (vendor); breakout unverified"])
def test_logic_voltage_unverified_warns_once(monkeypatch, value):
    _with_logic_voltage(monkeypatch, value)
    issues = checks.logic_voltage_unverified(_buzzer_state(BUZZER_ROWS))
    assert len(issues) == 1 and issues[0].severity == "warning"
    assert "active_buzzer" in issues[0].message


def test_logic_voltage_cited_no_warning(monkeypatch):
    _with_logic_voltage(monkeypatch, "5V operating voltage (vendor manual)")
    assert checks.logic_voltage_unverified(_buzzer_state(BUZZER_ROWS)) == []


def test_logic_voltage_unverified_no_parts():
    assert checks.logic_voltage_unverified(ProjectState(project_id="p", prompt="x")) == []


# ---- sketch_matches_wiring


SKETCH = """
const uint8_t BUZZER_PIN = 8;   // buzzer
const int SENSOR_PIN = A0;
#define LED_PIN 13
const uint8_t SCREEN_WIDTH = 128;
const uint8_t OLED_ADDRESS = 0x3C;
"""


def test_sketch_pins_parsed():
    assert checks._sketch_pins(SKETCH) == [
        ("BUZZER_PIN", "D8"),
        ("SENSOR_PIN", "A0"),
        ("LED_PIN", "D13"),
    ]


def test_sketch_matches_wiring_ok():
    rows = [*BUZZER_ROWS, _wire("BZ1", "X", "A0", "analog"), _wire("BZ1", "Y", "D13", "digital")]
    assert checks.sketch_matches_wiring(_buzzer_state(rows, SKETCH)) == []


MOVED_ROWS = [
    r.model_copy(update={"board_pin": "D2"}) if r.part_pin == "I/O" else r for r in BUZZER_ROWS
]


def test_sketch_matches_wiring_errors_on_moved_pin():
    issues = checks.sketch_matches_wiring(
        _buzzer_state(MOVED_ROWS, "const uint8_t BUZZER_PIN = 8;")
    )
    assert [(i.ref, i.severity) for i in issues] == [("D8", "error")]


def test_sketch_matches_wiring_only_warns_for_fixture_sketch():
    s = _buzzer_state(MOVED_ROWS, "const uint8_t BUZZER_PIN = 8;")
    fw = s.builder.firmware.model_copy(update={"source": "FIXTURE"})
    s = apply_result(s, "builder", {"firmware": fw})
    issues = checks.sketch_matches_wiring(s)
    assert [(i.ref, i.severity) for i in issues] == [("D8", "warning")]


@pytest.mark.parametrize("fid", FIXTURE_IDS)
def test_generated_firmware_matches_wiring(fid):
    choices = [
        PartChoice.model_validate(c) for c in load_json(fid, "part_choices.json")["part_choices"]
    ]
    s = apply_result(ProjectState(project_id="p", prompt="x"), "ideator", {"part_choices": choices})
    s = apply_result(s, builder_core.TEAM, builder_core.run(s, []))
    assert s.builder.firmware.source == "LIBRARY"
    signal_pins = {
        w.board_pin for w in s.builder.wiring if w.signal in {"digital", "analog", "pwm"}
    }
    assert {pin for _, pin in checks._sketch_pins(s.builder.firmware.sketch)} == signal_pins
    assert checks.sketch_matches_wiring(s) == []


def _with_logic_voltage(monkeypatch, value: str) -> None:
    modules = dict(checks._modules())
    modules["active_buzzer"] = modules["active_buzzer"].model_copy(update={"logic_voltage": value})
    monkeypatch.setattr(checks, "_modules", lambda: modules)


def test_logic_voltage_cited_but_unverified_still_warns(monkeypatch):
    _with_logic_voltage(
        monkeypatch,
        "chip VDD 2.15-5.5V (datasheet p.6, Table 4); breakout level shifting UNVERIFIED",
    )
    issues = checks.logic_voltage_unverified(_buzzer_state(BUZZER_ROWS))
    assert len(issues) == 1 and "active_buzzer" in issues[0].message


def test_logic_voltage_cited_and_verified_no_warning(monkeypatch):
    _with_logic_voltage(monkeypatch, "SYNTHETIC test value, not real data")
    assert checks.logic_voltage_unverified(_buzzer_state(BUZZER_ROWS)) == []


# ---- LCSC / price / stock warnings


def _pcb_state(*pcbs: PcbPart, qty: int = 1) -> ProjectState:
    s = ProjectState(project_id="p", prompt="x")
    bom = [
        BomLine(
            ref=f"U{i}",
            role=f"r{i}",
            qty=qty,
            prototype=PrototypePart(breakout_name="b"),
            pcb=pcb,
            source="LIBRARY",
        )
        for i, pcb in enumerate(pcbs, start=1)
    ]
    return apply_result(s, "builder", {"bom": bom})


PRICED = PcbPart(chip="c", lcsc="C1", unit_price_usd=1.0, stock=10)


def test_price_checks_clean_bom():
    s = _pcb_state(PRICED, PRICED)
    assert checks.lcsc_unknown(s) + checks.price_missing(s) + checks.out_of_stock(s) == []


def test_lcsc_unknown_lists_refs_as_one_warning():
    s = _pcb_state(PcbPart(chip="c"), PRICED, PcbPart(chip="c"))
    issues = checks.lcsc_unknown(s)
    assert len(issues) == 1
    assert issues[0].severity == "warning" and issues[0].team == "builder"
    assert "U1, U3" in issues[0].message
    assert issues[0].ref is None


def test_price_missing_skips_c_todo_lines():
    s = _pcb_state(PcbPart(chip="c"), PcbPart(chip="c", lcsc="C2"))
    issues = checks.price_missing(s)
    assert [i.ref for i in issues] == ["U2"]
    assert issues[0].severity == "warning"


def test_out_of_stock_zero_and_below_qty():
    s = _pcb_state(
        PcbPart(chip="c", lcsc="C1", unit_price_usd=1.0, stock=0),
        PcbPart(chip="c", lcsc="C2", unit_price_usd=1.0, stock=1),
        PcbPart(chip="c", lcsc="C3", unit_price_usd=1.0, stock=None),
        PcbPart(chip="c", lcsc="C4", unit_price_usd=1.0, stock=5),
        qty=2,
    )
    issues = checks.out_of_stock(s)
    assert len(issues) == 1 and "U1, U2" in issues[0].message
    assert issues[0].severity == "warning"


def test_price_checks_run_after_builder():
    names = {c.__name__ for c in reviewer_core.CHECKS_AFTER["builder"]}
    assert {"lcsc_unknown", "price_missing", "out_of_stock"} <= names


# ---- uncovered_items


def _with_uncovered(items: list[str]) -> ProjectState:
    return apply_result(ProjectState(project_id="p", prompt="x"), "ideator", {"uncovered": items})


def test_uncovered_empty():
    assert checks.uncovered_items(_with_uncovered([])) == []


def test_uncovered_one_warning_in_order_without_duplicates():
    issues = checks.uncovered_items(_with_uncovered(["GPS", "buzzer", "GPS", "camera"]))
    assert len(issues) == 1
    issue = issues[0]
    assert issue.check == "uncovered_items" and issue.team == "ideator"
    assert issue.severity == "warning" and issue.ref is None
    assert issue.message == "The parts library can't cover yet: GPS, buzzer, camera."


def test_uncovered_never_burns_ideator_retries():
    state = apply_result(_full_state("temp_oled"), "ideator", {"uncovered": ["GPS"]})
    issues = reviewer_core.review("ideator", state)
    assert [i.check for i in issues if i.severity == "warning"] == ["uncovered_items"]
    assert reviewer_core.errors(issues) == []


# ---- threshold_missing


def _plant_with_threshold(threshold):
    s = _full_state("plant_alarm")
    spec = s.questioner.spec.model_copy(update={"threshold": threshold})
    return s.model_copy(update={"questioner": s.questioner.model_copy(update={"spec": spec})})


def test_threshold_missing_warns_for_plant_alarm():
    issues = checks.threshold_missing(_plant_with_threshold(None))
    assert [(i.check, i.team, i.severity, i.ref) for i in issues] == [
        ("threshold_missing", "questioner", "warning", "moisture")
    ]
    assert "calibration mode" in issues[0].message


def test_threshold_given_in_reading_unit_ok():
    thr = Threshold(value=612, unit="raw", direction="above")
    assert checks.threshold_missing(_plant_with_threshold(thr)) == []


def test_threshold_in_wrong_unit_warns():
    thr = Threshold(value=30, unit="%", direction="below")
    issues = checks.threshold_missing(_plant_with_threshold(thr))
    assert len(issues) == 1 and "unit (%)" in issues[0].message


def test_threshold_not_needed_without_actuator():
    assert checks.threshold_missing(_full_state("temp_oled")) == []


# ---- design sweep regressions


def _library_state(module_ids, roles=None, threshold=None):
    from shared.schemas import Spec

    choices = [
        PartChoice(role=(roles or module_ids)[i], module_id=m, name=m, reason="t", source="LLM")
        for i, m in enumerate(module_ids)
    ]
    s = ProjectState(project_id="p", prompt="x")
    spec = Spec(summary="x", power="USB", threshold=threshold, source="LLM")
    s = apply_result(s, "questioner", {"spec": spec})
    s = apply_result(s, "ideator", {"part_choices": choices})
    return apply_result(s, "builder", builder_core.run(s, []))


def test_on_off_trigger_needs_no_threshold():
    assert checks.threshold_missing(_library_state(["pir_motion_sensor", "led"])) == []


def test_threshold_missing_message_speaks_to_the_user():
    issues = checks.threshold_missing(_plant_with_threshold(None))
    assert "Serial Monitor at 9600 baud" in issues[0].message
    assert "Ask the user" not in issues[0].message


def test_i2c_address_conflict_from_default_addresses():
    issues = checks.i2c_address_conflict(_library_state(["sht31", "sht31"]))
    assert [(i.check, i.severity, i.ref) for i in issues] == [
        ("i2c_address_conflict", "warning", "0x44")
    ]
    assert "U2, U3 share" in issues[0].message
    assert checks.i2c_address_conflict(_library_state(["sht31", "ssd1306_oled"])) == []


def test_same_role_parts_are_still_checked():
    s = _library_state(["led", "led"], roles=["indicator", "indicator"])
    wiring = [w for w in s.builder.wiring if not (w.part_ref == "D2" and w.signal == "digital")]
    s = s.model_copy(update={"builder": s.builder.model_copy(update={"wiring": wiring})})
    issues = checks.module_pins_wired(s)
    assert [i.ref for i in issues] == ["D2"]


def test_not_compiled_warning_says_how_to_compile():
    issues = checks.firmware_valid(_library_state(["led"]))
    assert [i.severity for i in issues] == ["warning"]
    assert "./scripts/arduino_setup.sh" in issues[0].message
