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
