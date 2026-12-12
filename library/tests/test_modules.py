import re
from pathlib import Path

import pytest

from library.schema import MODULES_DIR, TODO, load_all, load_board, load_module

LIBS_FILE = Path(__file__).resolve().parents[2] / "fixtures" / "arduino-libs.txt"
PINNED = {
    line.strip() for line in LIBS_FILE.read_text().splitlines() if line.strip()[:1] not in ("", "#")
}
PATHS = sorted(MODULES_DIR.glob("*.yaml"))


def test_library_not_empty():
    assert load_all()


@pytest.mark.parametrize("path", PATHS, ids=lambda p: p.stem)
def test_module_valid(path):
    m = load_module(path)
    assert m.id == path.stem
    if m.interface == "i2c":
        assert m.i2c_addresses, "I2C modules must list at least one cited address"
    if m.arduino_library:
        lib = m.arduino_library
        for entry in [f"{lib.name}@{lib.version}", *lib.depends]:
            assert entry in PINNED, f"{entry} missing from fixtures/arduino-libs.txt"


@pytest.mark.parametrize("path", PATHS, ids=lambda p: p.stem)
def test_specs_cite_a_page(path):
    """A spec with a real value must cite a datasheet page; unverified ones stay TODO."""
    for spec in load_module(path).key_specs:
        if spec.value != TODO:
            assert spec.page is not None, f"{spec.name} has a value but no page"


FIXTURES_DIR = Path(__file__).resolve().parents[2] / "fixtures"


def test_fixture_part_choices_exist_in_library():
    """Every module the demo Ideator picks must be in the library (the Builder reads it)."""
    import json

    modules = load_all()
    for path in sorted(FIXTURES_DIR.glob("*/part_choices.json")):
        for choice in json.loads(path.read_text())["part_choices"]:
            assert choice["module_id"] in modules, f"{path.parent.name}: {choice['module_id']}"


def test_board_loads_and_pins_are_consistent():
    board = load_board()
    pins = board.pins
    assert board.fqbn == "arduino:avr:uno"
    assert set(pins.pwm) <= set(pins.digital)
    assert set(pins.serial) <= set(pins.digital)
    assert {pins.i2c_sda, pins.i2c_scl} <= set(pins.analog)


_PLACEHOLDER = re.compile(r"\{([A-Z][A-Z0-9_]*)\}")
_SHOW_ONLY = {"LABEL", "VALUE", "UNIT", "DECIMALS"}


@pytest.mark.parametrize("path", PATHS, ids=lambda p: p.stem)
def test_firmware_snippet_placeholders_resolvable(path):
    """Every placeholder in a snippet names something the Builder can fill for this module."""
    m = load_module(path)
    if m.firmware is None:
        pytest.skip("no firmware snippet (Builder emits a TODO comment)")
    fw = m.firmware
    signal_pins = {
        re.sub(r"[^A-Z0-9]", "_", p.pin.upper())
        for p in m.pinout
        if p.function in {"digital", "analog", "pwm"}
    }
    known = {"REF", "OBJ"} | {f"PIN_{p}" for p in signal_pins}
    if m.i2c_addresses:
        known.add("I2C_ADDRESS")
    fields = {
        "globals": fw.globals,
        "setup": fw.setup,
        "alarm_on": fw.alarm_on,
        "alarm_off": fw.alarm_off,
        "show_begin": fw.show_begin,
        "show_end": fw.show_end,
        "show": fw.show,
        **{f"readings.{r.name}": r.expr for r in fw.readings},
    }
    for field, code in fields.items():
        allowed = known | _SHOW_ONLY if field == "show" else known
        unknown = set(_PLACEHOLDER.findall(code)) - allowed
        assert not unknown, f"{field}: unknown placeholders {sorted(unknown)}"
    if fw.show_begin or fw.show_end:
        assert fw.show, "show_begin/show_end without show"
    if m.category == "sensor":
        assert fw.readings, "sensor snippets should produce at least one reading"
