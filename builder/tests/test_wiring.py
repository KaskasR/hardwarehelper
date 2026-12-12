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
            "pinout": [
                {"pin": p[0], "function": p[1], **({"role": p[2]} if len(p) > 2 else {})}
                for p in pinout
            ],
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


SPI_PINOUT = [
    ("VCC", "power"),
    ("GND", "ground"),
    ("DIN", "spi", "mosi"),
    ("DOUT", "spi", "miso"),
    ("CLK", "spi", "sck"),
    ("CS", "spi", "cs"),
]
SPI_PINS = {"D10", "D11", "D12", "D13"}


def _spi_mod(mid="spi_mod"):
    return _module(mid, SPI_PINOUT, "spi")


def _uart_mod():
    pinout = [("VCC", "power"), ("TX", "uart", "tx"), ("RX", "uart", "rx"), ("GND", "ground")]
    return _module("uart_mod", pinout, "uart")


def _onewire_mod():
    return _module("ow", [("VCC", "power"), ("DQ", "onewire", "data")], "onewire")


def _sig(rows):
    return [(r.part_ref, r.part_pin, r.board_pin, r.net) for r in rows if r.board_pin not in RAILS]


def test_spi_part_uses_hardware_bus_and_free_cs():
    rows = _wire([_choice("spi_mod")], {"spi_mod": _spi_mod()})
    assert _sig(rows) == [
        ("U2", "DIN", "D11", "MOSI"),
        ("U2", "DOUT", "D12", "MISO"),
        ("U2", "CLK", "D13", "SCK"),
        ("U2", "CS", "D2", "U2_CS"),
    ]
    assert all(r.signal == "spi" for r in rows if r.board_pin not in RAILS)
    _signal_pins_unique(rows)


def test_two_spi_parts_share_bus_with_distinct_cs():
    modules = {"a": _spi_mod("a"), "b": _spi_mod("b")}
    rows = _wire([_choice("a"), _choice("b")], modules)
    bus = [(r.part_ref, r.board_pin, r.net) for r in rows if r.net in {"MOSI", "MISO", "SCK"}]
    assert bus == [
        ("U2", "D11", "MOSI"),
        ("U2", "D12", "MISO"),
        ("U2", "D13", "SCK"),
        ("U3", "D11", "MOSI"),
        ("U3", "D12", "MISO"),
        ("U3", "D13", "SCK"),
    ]
    cs = [(r.board_pin, r.net) for r in rows if r.part_pin == "CS"]
    assert cs == [("D2", "U2_CS"), ("D3", "U3_CS")]
    _signal_pins_unique(rows)


def test_uart_part_gets_two_free_digital_pins():
    rows = _wire([_choice("uart_mod")], {"uart_mod": _uart_mod()})
    uart = [r for r in rows if r.signal == "uart"]
    assert [(r.part_pin, r.board_pin, r.net) for r in uart] == [
        ("TX", "D2", "U2_TX"),
        ("RX", "D3", "U2_RX"),
    ]
    assert not {r.board_pin for r in uart} & {"D0", "D1"}
    counts = _signal_pins_unique(rows)
    assert all(c == 1 for c in counts.values())


def test_onewire_part_gets_one_digital_pin():
    rows = _wire([_choice("ow")], {"ow": _onewire_mod()})
    assert [(r.part_pin, r.board_pin, r.net, r.signal) for r in rows] == [
        ("VCC", "5V", "5V", "power"),
        ("DQ", "D2", "U2_DQ", "onewire"),
    ]


def test_i2c_and_spi_together_keep_digital_off_spi_pins():
    dig = _module("dig", [(f"IN{i}", "digital") for i in range(10)])
    modules = {**load_all(), "spi_mod": _spi_mod(), "dig": dig}
    rows = _wire([_choice("sht31"), _choice("spi_mod"), _choice("dig")], modules)
    pins = {r.net: r.board_pin for r in rows}
    assert (pins["SDA"], pins["SCL"]) == ("A4", "A5")
    assert (pins["MOSI"], pins["MISO"], pins["SCK"]) == ("D11", "D12", "D13")
    dig_pins = [r.board_pin for r in rows if r.signal == "digital"]
    # CS took D2; D10-D13 reserved for SPI; pool runs out after D9
    assert dig_pins == ["D3", "D4", "D5", "D6", "D7", "D8", "D9"]
    _signal_pins_unique(rows)


def test_pwm_alongside_spi_avoids_d10_d11():
    pwm = _module("pw", [(f"P{i}", "pwm") for i in range(6)], "pwm")
    rows = _wire([_choice("spi_mod"), _choice("pw")], {"spi_mod": _spi_mod(), "pw": pwm})
    assert [r.board_pin for r in rows if r.signal == "pwm"] == ["D3", "D5", "D6", "D9"]
    _signal_pins_unique(rows)


def test_pwm_uses_d10_d11_without_spi():
    pwm = _module("pw", [(f"P{i}", "pwm") for i in range(6)], "pwm")
    rows = _wire([_choice("pw")], {"pw": pwm})
    assert [r.board_pin for r in rows] == ["D3", "D5", "D6", "D9", "D10", "D11"]


def test_exhausted_pool_leaves_cs_uart_onewire_unwired():
    board = _tiny_board(digital=["D0", "D1", "D2"], pwm=["D2"])
    modules = {"spi_mod": _spi_mod(), "uart_mod": _uart_mod(), "ow": _onewire_mod()}
    rows = _wire([_choice("spi_mod"), _choice("uart_mod"), _choice("ow")], modules, board)
    assert _sig(rows) == [
        ("U2", "DIN", "D11", "MOSI"),
        ("U2", "DOUT", "D12", "MISO"),
        ("U2", "CLK", "D13", "SCK"),
        ("U2", "CS", "D2", "U2_CS"),
    ]
    assert {r.part_ref for r in rows} == {"U2", "U3", "U4"}  # rails still wired


def test_deterministic_with_spi_uart_onewire():
    modules = {"spi_mod": _spi_mod(), "uart_mod": _uart_mod(), "ow": _onewire_mod()}
    c = [_choice("spi_mod"), _choice("uart_mod"), _choice("ow")]
    rows = _wire(c, modules)
    assert rows == _wire(c, modules)
    assert not {r.board_pin for r in rows if r.signal in {"uart", "onewire"}} & SPI_PINS
    _signal_pins_unique(rows)


def test_deterministic():
    c = _choices("plant_alarm")
    assert _wire(c) == _wire(c)
