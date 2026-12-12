from collections import Counter

from builder.bom import build_bom
from builder.wiring import assign_wiring
from library.schema import Board, Module, load_all, load_board
from shared.fixtures import load_json
from shared.schemas import PartChoice

RAILS = {"5V", "GND"}


def _choices(fid):
    return [
        PartChoice.model_validate(c) for c in load_json(fid, "part_choices.json")["part_choices"]
    ]


def _choice(module_id):
    return PartChoice(role="r", module_id=module_id, name=module_id, reason="test", source="LLM")


def _wire(choices, modules=None, board=None):
    modules = modules or load_all()
    board = board or load_board()
    bom = build_bom(choices, modules, board)
    return assign_wiring(bom, choices, modules, board)


def _module(mid, pinout, interface="digital"):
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
            "pinout": [{"pin": p, "function": f} for p, f in pinout],
            "datasheet": {"path": "TODO", "url": "TODO"},
        }
    )


def _tiny_board(**pins):
    data = load_board().model_dump()
    data["pins"].update(pins)
    return Board.model_validate(data)


def _signal_pins_unique(rows):
    counts = Counter(r.board_pin for r in rows if r.signal not in {"power", "ground"})
    nets = {}
    for r in rows:
        if r.board_pin not in RAILS:
            nets.setdefault(r.board_pin, set()).add(r.net)
    assert all(len(n) == 1 for n in nets.values()), nets
    return counts


def test_temp_oled_wiring():
    rows = _wire(_choices("temp_oled"))
    got = [(r.part_ref, r.part_pin, r.board_pin, r.net, r.signal) for r in rows]
    assert got == [
        ("U2", "GND", "GND", "GND", "ground"),
        ("U2", "VCC", "5V", "5V", "power"),
        ("U2", "SCL", "A5", "SCL", "i2c_scl"),
        ("U2", "SDA", "A4", "SDA", "i2c_sda"),
        ("U3", "VIN", "5V", "5V", "power"),
        ("U3", "GND", "GND", "GND", "ground"),
        ("U3", "SCL", "A5", "SCL", "i2c_scl"),
        ("U3", "SDA", "A4", "SDA", "i2c_sda"),
    ]
    assert all(r.source == "LIBRARY" for r in rows)
    # tests/test_pipeline.py duplicates wiring[2] to provoke "pin used twice"
    assert rows[2].board_pin not in RAILS
    _signal_pins_unique(rows)


def test_plant_alarm_wiring():
    rows = _wire(_choices("plant_alarm"))
    sig = {(r.part_ref, r.part_pin): (r.board_pin, r.net) for r in rows}
    assert sig[("U2", "AOUT")] == ("A0", "U2_AOUT")
    assert sig[("BZ1", "I/O")] == ("D2", "BZ1_I/O")
    assert sig[("U2", "VCC")] == ("5V", "5V") and sig[("BZ1", "GND")] == ("GND", "GND")
    assert len(rows) == 6
    _signal_pins_unique(rows)


def test_analog_skips_i2c_pins_when_i2c_present():
    analog = _module("ana", [(f"OUT{i}", "analog") for i in range(6)], "analog")
    modules = {**load_all(), "ana": analog}
    rows = _wire([_choice("sht31"), _choice("ana")], modules)
    analog_pins = [r.board_pin for r in rows if r.signal == "analog"]
    assert analog_pins == ["A0", "A1", "A2", "A3"]  # A4/A5 reserved for I2C; rest skipped
    _signal_pins_unique(rows)


def test_analog_uses_a4_a5_without_i2c():
    analog = _module("ana", [(f"OUT{i}", "analog") for i in range(6)], "analog")
    rows = _wire([_choice("ana")], {"ana": analog})
    assert [r.board_pin for r in rows] == ["A0", "A1", "A2", "A3", "A4", "A5"]


def test_digital_skips_serial_and_pwm_shares_pool():
    dig = _module("dig", [("IN1", "digital"), ("IN2", "digital")])
    pwm = _module("pw", [("P", "pwm")], "pwm")
    rows = _wire([_choice("dig"), _choice("pw")], {"dig": dig, "pw": pwm})
    assert [r.board_pin for r in rows] == ["D2", "D3", "D5"]  # D3 used as digital
    counts = _signal_pins_unique(rows)
    assert all(c == 1 for c in counts.values())


def test_no_signal_pin_reused_across_many_parts():
    buzzers = [_choice("active_buzzer") for _ in range(5)]
    rows = _wire([*buzzers, _choice("capacitive_soil_moisture"), *_choices("temp_oled")])
    counts = _signal_pins_unique(rows)
    non_bus = [p for p in counts if p not in {"A4", "A5"}]
    assert all(counts[p] == 1 for p in non_bus)


def test_pool_exhaustion_skips_pin_without_crash():
    board = _tiny_board(digital=["D0", "D1", "D2"], pwm=["D2"])
    many = [_choice("active_buzzer") for _ in range(3)]
    rows = _wire(many, board=board)
    digital = [r for r in rows if r.signal == "digital"]
    assert [(r.part_ref, r.board_pin) for r in digital] == [("BZ1", "D2")]
    assert {r.part_ref for r in rows} == {"BZ1", "BZ2", "BZ3"}  # rails still wired


def test_unsupported_functions_not_wired():
    spi = _module("spi_mod", [("VCC", "power"), ("MOSI", "spi"), ("RX", "uart"), ("DQ", "onewire")])
    rows = _wire([_choice("spi_mod")], {"spi_mod": spi})
    assert [r.part_pin for r in rows] == ["VCC"]


def test_deterministic():
    c = _choices("plant_alarm")
    assert _wire(c) == _wire(c)
