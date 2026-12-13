import re

import pytest

from builder.bom import build_bom
from builder.firmware import (
    FirmwareError,
    generate_firmware,
    pin_constant,
    pin_key,
    pin_value,
    substitute,
)
from builder.wiring import assign_wiring
from library.schema import FirmwareSnippet, Module, load_all, load_board
from reviewer.checks import _pinned_libraries, _sketch_pins, sketch_matches_wiring
from shared.fixtures import FIXTURE_IDS, load_json
from shared.schemas import PartChoice, ProjectState, Threshold, WiringRow, apply_result

MODULES = load_all()
BOARD = load_board()


def _choice(module_id, role="r", i2c_address=None):
    return PartChoice(
        role=role,
        module_id=module_id,
        name=module_id,
        reason="test",
        i2c_address=i2c_address,
        source="FIXTURE",
    )


def _design(choices, modules=MODULES):
    bom = build_bom(choices, modules, BOARD)
    wiring = assign_wiring(bom, choices, modules, BOARD)
    return bom, wiring, generate_firmware(bom, wiring, choices, modules)


def _fixture_choices(fid):
    return [
        PartChoice.model_validate(c) for c in load_json(fid, "part_choices.json")["part_choices"]
    ]


def test_pin_names():
    assert pin_key("I/O") == "I_O"
    assert pin_constant("BZ1", "I/O") == "BZ1_I_O_PIN"
    assert pin_value("D8") == "8" and pin_value("A0") == "A0"
    with pytest.raises(FirmwareError):
        pin_value("5V")


def test_substitute_resolves_and_leaves_cpp_braces():
    code = "if (x) { f({PIN_A}, {I2C_ADDRESS}); } for (;;) {}"
    out = substitute(code, {"PIN_A": "U2_A_PIN", "I2C_ADDRESS": "0x3C"}, "t")
    assert out == "if (x) { f(U2_A_PIN, 0x3C); } for (;;) {}"


def test_substitute_unresolved_raises():
    with pytest.raises(FirmwareError, match=r"\{PIN_NOPE\}"):
        substitute("digitalWrite({PIN_NOPE}, HIGH);", {}, "t")


@pytest.mark.parametrize("fid", FIXTURE_IDS)
def test_pin_constants_match_wiring(fid):
    _, wiring, fw = _design(_fixture_choices(fid))
    signal_pins = {w.board_pin for w in wiring if w.signal in {"digital", "analog", "pwm"}}
    sketch_pins = _sketch_pins(fw.sketch)  # the Reviewer's own parser
    assert {pin for _, pin in sketch_pins} == signal_pins
    assert all("PIN" in name for name, _ in sketch_pins)
    assert not re.search(r"\{[A-Z][A-Z0-9_]*\}", fw.sketch), "unresolved placeholder"


@pytest.mark.parametrize("fid", FIXTURE_IDS)
def test_libraries_match_fixture_and_are_pinned(fid):
    _, _, fw = _design(_fixture_choices(fid))
    assert fw.libraries == load_json(fid, "firmware.json")["libraries"]
    assert set(fw.libraries) <= _pinned_libraries()
    assert fw.source == "LIBRARY" and fw.compile_status == "not_run"
    assert "void setup()" in fw.sketch and "void loop()" in fw.sketch


def test_includes_deduped():
    _, _, fw = _design([_choice("ssd1306_oled", i2c_address="0x3C"), _choice("sht31")])
    includes = re.findall(r"^#include <(.+)>$", fw.sketch, re.MULTILINE)
    assert includes == ["Wire.h", "Adafruit_GFX.h", "Adafruit_SSD1306.h", "Adafruit_SHT31.h"]


def test_i2c_address_from_choice_else_first_cited():
    _, _, fw = _design([_choice("ssd1306_oled", i2c_address="0x3D"), _choice("sht31")])
    assert "begin(SSD1306_SWITCHCAPVCC, 0x3D)" in fw.sketch
    assert f"u3_sht31.begin({MODULES['sht31'].i2c_addresses[0].value})" in fw.sketch


def test_two_instances_get_distinct_names():
    _, _, fw = _design([_choice("sht31", i2c_address="0x44"), _choice("sht31", i2c_address="0x45")])
    assert "Adafruit_SHT31 u2_sht31;" in fw.sketch and "Adafruit_SHT31 u3_sht31;" in fw.sketch
    assert "float u2_temperature" in fw.sketch and "float u3_temperature" in fw.sketch


def _with_threshold(choices, threshold):
    bom = build_bom(choices, MODULES, BOARD)
    wiring = assign_wiring(bom, choices, MODULES, BOARD)
    return generate_firmware(bom, wiring, choices, MODULES, threshold=threshold)


def _thr(value, unit, direction="above", reading=None):
    return Threshold(value=value, unit=unit, direction=direction, reading=reading)


def test_no_threshold_generates_calibration_mode_not_a_number():
    _, _, fw = _design(_fixture_choices("plant_alarm"))
    assert "const float THRESHOLD" not in fw.sketch and "0.0" not in fw.sketch
    assert "// #define THRESHOLD <your value>" in fw.sketch
    assert "#ifdef THRESHOLD" in fw.sketch and "#else" in fw.sketch
    assert "if (u2_moisture > THRESHOLD)" in fw.sketch
    assert "dry air" in fw.sketch  # the module's cited calibrate hint
    assert len(fw.notes) == 1 and fw.notes[0].startswith("Calibrate first: No alarm level")


def test_spec_threshold_is_used_with_direction():
    choices = _fixture_choices("plant_alarm")
    fw = _with_threshold(choices, _thr(612, "raw"))
    assert "const float THRESHOLD = 612.0;" in fw.sketch
    assert "if (u2_moisture > THRESHOLD)" in fw.sketch
    assert "#ifdef THRESHOLD" not in fw.sketch and "CALIBRATION" not in fw.sketch
    assert "above 612.0 raw" in fw.notes[0]
    fw = _with_threshold(choices, _thr(612, "RAW", "below", "moisture"))
    assert "if (u2_moisture < THRESHOLD)" in fw.sketch


def test_threshold_with_wrong_unit_or_reading_falls_back_to_calibration():
    choices = _fixture_choices("plant_alarm")
    fw = _with_threshold(choices, _thr(30, "%"))
    assert "// #define THRESHOLD <your value>" in fw.sketch
    assert "unit (%)" in fw.notes[0]
    fw = _with_threshold(choices, _thr(500, "raw", reading="temperature"))
    assert "no reading named 'temperature'" in fw.notes[0]


def test_threshold_without_actuator_is_noted():
    fw = _with_threshold(_fixture_choices("temp_oled"), _thr(30, "C"))
    assert "THRESHOLD" not in fw.sketch
    assert fw.notes == ["The spec's threshold wasn't used: the design has no actuator to drive."]


def test_missing_snippet_gets_todo_and_still_has_pins():
    modules = dict(MODULES)
    modules["active_buzzer"] = MODULES["active_buzzer"].model_copy(update={"firmware": None})
    _, wiring, fw = _design(_fixture_choices("plant_alarm"), modules)
    assert "// TODO: no firmware snippet for active_buzzer (BZ1)" in fw.sketch
    assert "THRESHOLD" not in fw.sketch  # no actuator snippet left, so no alarm logic
    bz_pin = next(w.board_pin for w in wiring if w.part_ref == "BZ1" and w.signal == "digital")
    assert ("BZ1_I_O_PIN", bz_pin) in _sketch_pins(fw.sketch)  # still declared, so it matches


def test_snippet_with_unknown_placeholder_raises():
    modules = dict(MODULES)
    bad = FirmwareSnippet(setup="pinMode({PIN_MISSING}, OUTPUT);")
    modules["active_buzzer"] = MODULES["active_buzzer"].model_copy(update={"firmware": bad})
    with pytest.raises(FirmwareError, match=r"BZ1 \(active_buzzer\).*PIN_MISSING"):
        _design(_fixture_choices("plant_alarm"), modules)


# ---- spi / uart / onewire pin constants (synthetic modules, hand-built wiring rows that
# follow builder/wiring.py's rules: SPI data pins on D11-D13, everything else on free pins)


def _module(mid, interface, pins, firmware):
    return Module.model_validate(
        {
            "id": mid,
            "name": mid,
            "category": "sensor",
            "breakout": {"name": mid, "buy_link": "TODO"},
            "chip": "TODO",
            "lcsc": "C_TODO",
            "jlcpcb_class": "TODO",
            "arduino_library": None,
            "interface": interface,
            "logic_voltage": "TODO",
            "pinout": [{"pin": p, "function": f, "role": r} for p, f, r in pins],
            "datasheet": {"path": "TODO", "url": "TODO"},
            "firmware": firmware,
        }
    )


def _rows(ref, wires):
    return [
        WiringRow(net=net, board_pin=bp, part_ref=ref, part_pin=pin, signal=sig, source="LIBRARY")
        for pin, bp, net, sig in wires
    ]


POWER = [("VCC", "5V", "5V", "power"), ("GND", "GND", "GND", "ground")]


def _synthetic(module, wires):
    """(wiring, firmware, state) for a design with just `module` (BOM ref U2)."""
    modules = {module.id: module}
    choices = [_choice(module.id)]
    bom = build_bom(choices, modules, BOARD)
    assert bom[1].ref == "U2"
    wiring = _rows("U2", POWER + wires)
    fw = generate_firmware(bom, wiring, choices, modules)
    s = apply_result(ProjectState(project_id="p", prompt="x"), "ideator", {"part_choices": choices})
    s = apply_result(s, "builder", {"bom": bom, "wiring": wiring, "firmware": fw})
    return wiring, fw, s


ONEWIRE = _module(
    "ow_sensor",
    "onewire",
    [("VCC", "power", None), ("GND", "ground", None), ("DQ", "onewire", "data")],
    {
        "setup": "pinMode({PIN_DQ}, INPUT_PULLUP);",
        "readings": [
            {"name": "level", "label": "L", "expr": "digitalRead({PIN_DQ})", "unit": "raw"}
        ],
    },
)


def test_onewire_pin_gets_constant_matching_wiring():
    wiring, fw, s = _synthetic(ONEWIRE, [("DQ", "D2", "U2_DQ", "onewire")])
    assert "const uint8_t U2_DQ_PIN = 2;  // U2 DQ" in fw.sketch
    assert "pinMode(U2_DQ_PIN, INPUT_PULLUP);" in fw.sketch
    assert "digitalRead(U2_DQ_PIN)" in fw.sketch
    assert _sketch_pins(fw.sketch) == [("U2_DQ_PIN", "D2")]
    assert sketch_matches_wiring(s) == []


SPI_PINS = [
    ("VCC", "power", None),
    ("GND", "ground", None),
    ("MOSI", "spi", "mosi"),
    ("MISO", "spi", "miso"),
    ("SCK", "spi", "sck"),
    ("CS", "spi", "cs"),
]
SPI_WIRES = [
    ("MOSI", "D11", "MOSI", "spi"),
    ("MISO", "D12", "MISO", "spi"),
    ("SCK", "D13", "SCK", "spi"),
    ("CS", "D2", "U2_CS", "spi"),
]


def test_spi_only_cs_gets_constant():
    fw_block = {"setup": "pinMode({PIN_CS}, OUTPUT);\ndigitalWrite({PIN_CS}, HIGH);"}
    _, fw, s = _synthetic(_module("spi_part", "spi", SPI_PINS, fw_block), SPI_WIRES)
    assert _sketch_pins(fw.sketch) == [("U2_CS_PIN", "D2")]  # no MOSI/MISO/SCK constants
    assert "pinMode(U2_CS_PIN, OUTPUT);" in fw.sketch
    assert "digitalWrite(U2_CS_PIN, HIGH);" in fw.sketch
    assert sketch_matches_wiring(s) == []


def test_spi_data_pin_placeholder_is_unresolved():
    bad = _module("spi_part", "spi", SPI_PINS, {"setup": "pinMode({PIN_MOSI}, OUTPUT);"})
    with pytest.raises(FirmwareError, match=r"U2 \(spi_part\).*PIN_MOSI"):
        _synthetic(bad, SPI_WIRES)


def test_uart_pins_get_constants():
    uart = _module(
        "uart_part",
        "uart",
        [
            ("VCC", "power", None),
            ("GND", "ground", None),
            ("TX", "uart", "tx"),
            ("RX", "uart", "rx"),
        ],
        {
            "includes": ["SoftwareSerial.h"],
            "globals": "SoftwareSerial {OBJ}_serial({PIN_TX}, {PIN_RX});",
        },
    )
    wires = [("TX", "D2", "U2_TX", "uart"), ("RX", "D3", "U2_RX", "uart")]
    _, fw, s = _synthetic(uart, wires)
    assert _sketch_pins(fw.sketch) == [("U2_TX_PIN", "D2"), ("U2_RX_PIN", "D3")]
    assert "SoftwareSerial u2_serial(U2_TX_PIN, U2_RX_PIN);" in fw.sketch
    assert sketch_matches_wiring(s) == []


@pytest.mark.parametrize("fid", FIXTURE_IDS)
def test_fixture_sketches_unaffected_by_new_signals(fid):
    """The fixtures use no spi/uart/onewire pins, so their sketches are what they were
    before those signals got constants (checked byte-for-byte when the change landed).
    Pins: test_pin_constants_match_wiring; the rest is plain snippet stitching."""
    _, wiring, fw = _design(_fixture_choices(fid))
    assert not {w.signal for w in wiring} & {"spi", "uart", "onewire"}
    assert all(
        m.interface not in {"spi", "uart", "onewire"}
        for m in (MODULES[c.module_id] for c in _fixture_choices(fid))
    )


# ---- design sweep regressions (on/off sensors, int readings, display indentation)


def test_on_off_sensor_drives_alarm_without_threshold():
    fw = _with_threshold([_choice("pir_motion_sensor"), _choice("active_buzzer")], None)
    assert "if (u2_motion == HIGH) {" in fw.sketch
    assert "#define THRESHOLD" not in fw.sketch and "CALIBRATION" not in fw.sketch
    assert fw.notes[0].startswith("Alarm: BZ1 turns on while Motion (U2) reads 1 (HIGH)")


def test_on_off_sensor_wins_over_calibration_but_not_over_a_usable_threshold():
    choices = [_choice("sht31"), _choice("push_button"), _choice("led")]
    fw = _with_threshold(choices, None)
    assert "if (sw1_pressed == HIGH) {" in fw.sketch
    fw = _with_threshold(choices, _thr(30, "C"))
    assert "if (u2_temperature > THRESHOLD) {" in fw.sketch
    fw = _with_threshold(choices, _thr(30, "raw"))  # no reading in raw: button, say why
    assert "if (sw1_pressed == HIGH) {" in fw.sketch and "unit (raw)" in fw.notes[0]


def test_unnamed_threshold_picks_the_reading_in_its_unit():
    choices = [_choice("sht31"), _choice("photoresistor_module"), _choice("relay_module")]
    fw = _with_threshold(choices, _thr(500, "raw"))
    assert "if (u3_light > THRESHOLD) {" in fw.sketch


def test_int_readings_print_in_decimal_and_skip_nan_comment():
    choices = [_choice("capacitive_soil_moisture"), _choice("ssd1306_oled"), _choice("led")]
    fw = _with_threshold(choices, _thr(500, "raw"))
    assert "int u2_moisture = analogRead(U2_AOUT_PIN);" in fw.sketch
    assert "Serial.print(u2_moisture, DEC);" in fw.sketch  # print(int, 0) prints a raw byte
    assert "u3_display.print(u2_moisture, DEC);" in fw.sketch
    assert "NAN" not in fw.sketch
    fw = _with_threshold([_choice("sht31"), _choice("led")], _thr(30, "C"))
    assert "float u2_temperature" in fw.sketch and "NAN (sensor error)" in fw.sketch


def test_display_block_is_indented_inside_its_if():
    _, _, fw = _design([_choice("ssd1306_oled"), _choice("sht31")])
    lines = fw.sketch.splitlines()
    i = lines.index("  if (u2_ok) {")
    assert lines[i + 1] == "    u2_display.clearDisplay();"
    assert "    u2_display.display();" in lines and "  }" in lines[i:]


def test_notes_agree_with_several_actuators():
    fw = _with_threshold([_choice("sht31"), _choice("led"), _choice("led")], _thr(30, "C"))
    assert fw.notes[0].startswith("Alarm: D1, D2 turn on while")


def test_out_of_pins_leaves_a_todo_instead_of_raising():
    from builder import core

    choices = [_choice("push_button", role=f"button {i}") for i in range(30)]
    state = ProjectState(project_id="p", prompt="x")
    state = apply_result(state, "ideator", {"part_choices": choices})
    state = apply_result(state, core.TEAM, core.run(state, []))
    sketch = state.builder.firmware.sketch
    assert "// TODO: SW13 (push_button) pin(s) SIG not wired" in sketch
    assert "sw12_pressed" in sketch and "sw13_pressed" not in sketch
    from reviewer.checks import module_pins_wired

    issues = module_pins_wired(state)
    assert issues and issues[0].ref == "SW13"
    assert issues[0].message.startswith("Not enough free Arduino Uno R3 pins for SW13")
