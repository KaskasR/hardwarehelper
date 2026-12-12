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
from library.schema import FirmwareSnippet, load_all, load_board
from reviewer.checks import _pinned_libraries, _sketch_pins
from shared.fixtures import FIXTURE_IDS, load_json
from shared.schemas import PartChoice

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


def test_actuator_threshold_is_marked_placeholder():
    _, _, fw = _design(_fixture_choices("plant_alarm"))
    assert "const float THRESHOLD" in fw.sketch
    assert "placeholder" in fw.sketch and "TODO: calibrate" in fw.sketch
    assert "digitalWrite(BZ1_I_O_PIN, HIGH);" in fw.sketch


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
