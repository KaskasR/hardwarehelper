"""Validation model for library/modules/*.yaml. See library/README.md for the format.

Owner B. Pure: file reads only.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from shared.schemas import Signal

MODULES_DIR = Path(__file__).resolve().parent / "modules"
BOARDS_DIR = Path(__file__).resolve().parent / "boards"
DEFAULT_BOARD = "arduino_uno"
TODO = "TODO"


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Breakout(_M):
    name: str
    buy_link: str  # URL or TODO


class ArduinoLibrary(_M):
    name: str
    version: str
    depends: list[str] = Field(default_factory=list)


class Cited(_M):
    value: str
    source: str = Field(min_length=1)


class Gotcha(_M):
    text: str
    source: str = Field(min_length=1)


PinRole = Literal["mosi", "miso", "sck", "cs", "rx", "tx", "data"]
ROLES_BY_FUNCTION: dict[str, set[str]] = {
    "spi": {"mosi", "miso", "sck", "cs"},
    "uart": {"rx", "tx"},  # the MODULE's own RX/TX pin
    "onewire": {"data"},
}
ROLE_REQUIRED = {"spi", "uart"}  # onewire: role optional (data)


class Pin(_M):
    pin: str
    function: Signal  # same names as WiringRow.signal, so the Builder can wire by function
    role: PinRole | None = None  # spi: mosi/miso/sck/cs; uart: rx/tx; onewire: data

    @model_validator(mode="after")
    def _role_fits_function(self) -> Pin:
        allowed = ROLES_BY_FUNCTION.get(self.function, set())
        if self.role is None:
            if self.function in ROLE_REQUIRED:
                raise ValueError(
                    f"pin {self.pin}: {self.function} needs a role ({'/'.join(sorted(allowed))})"
                )
        elif self.role not in allowed:
            want = "/".join(sorted(allowed)) if allowed else "no role"
            raise ValueError(
                f"pin {self.pin}: role {self.role!r} doesn't fit {self.function} ({want})"
            )
        return self


class Datasheet(_M):
    path: str
    url: str


class KeySpec(_M):
    name: str
    value: str | float | int  # TODO until cited
    unit: str | None
    page: int | None = Field(ge=1)


class Reading(_M):
    """One value a sensor produces each loop. `expr` is a C++ expression (float or int)."""

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")  # C++ identifier part, e.g. temperature
    label: str  # shown on Serial and displays, ASCII (the default display font has no degree sign)
    expr: str  # e.g. "{OBJ}_sht31.readTemperature()" or "analogRead({PIN_AOUT})"
    unit: str  # ASCII, e.g. "C", "%RH", "raw"
    decimals: int = Field(default=1, ge=0, le=4)
    # How the user finds an alarm threshold for this reading (shown in calibration mode
    # when the spec has none). Must come from a cited source, e.g. a module gotcha.
    calibrate: str = ""


class FirmwareSnippet(_M):
    """Arduino code fragments the Builder stitches into one sketch (builder/firmware.py).

    Placeholders (resolved per BOM line; anything left unresolved is an error):
      {REF} BOM ref (U2), {OBJ} lower-case ref for C++ names (u2),
      {PIN_<NAME>} the generated pin constant for module pin <NAME> (upper-cased,
      non-alphanumerics -> _, so I/O -> {PIN_I_O}), {I2C_ADDRESS} the part choice's
      address (else the module's first cited address).
    show_* only (displays): {LABEL}, {VALUE}, {UNIT}, {DECIMALS} for one reading.
    """

    includes: list[str] = Field(default_factory=list)  # header names, e.g. "Wire.h"
    globals: str = ""  # object declarations; prefix names with {OBJ}_ so instances differ
    setup: str = ""  # runs in setup() after Serial.begin
    readings: list[Reading] = Field(default_factory=list)  # sensors
    show_begin: str = ""  # displays: once per loop before the readings
    show: str = ""  # displays: once per reading
    show_end: str = ""  # displays: once per loop after the readings
    alarm_on: str = ""  # actuators: run when the alarm condition is true
    alarm_off: str = ""  # actuators: run when it is false


class Module(_M):
    id: str
    name: str
    category: Literal["display", "sensor", "actuator", "input", "power", "comms"]
    ref_prefix: str = Field(default="U", pattern=r"^[A-Z]{1,3}$")  # BOM ref, e.g. BZ -> BZ1
    breakout: Breakout
    chip: str
    lcsc: str = Field(pattern=r"^(C\d+|C_TODO)$")
    jlcpcb_class: Literal["basic", "extended", "TODO"]
    arduino_library: ArduinoLibrary | None
    interface: Literal["i2c", "spi", "analog", "digital", "pwm", "onewire", "uart"]
    i2c_addresses: list[Cited] = Field(default_factory=list)
    logic_voltage: str
    pinout: list[Pin]
    gotchas: list[Gotcha] = Field(default_factory=list)
    datasheet: Datasheet
    key_specs: list[KeySpec] = Field(default_factory=list)
    firmware: FirmwareSnippet | None = None  # None: the Builder emits a TODO comment instead


class BoardPins(_M):
    """Pin names as used in WiringRow.board_pin."""

    digital: list[str]
    analog: list[str]
    pwm: list[str]
    i2c_sda: str
    i2c_scl: str
    spi_mosi: str
    spi_miso: str
    spi_sck: str
    spi_ss: str  # hardware SS; kept free when SPI is used (the AVR must stay SPI master)
    serial: list[str]
    power: list[str]
    ground: list[str]


class Board(_M):
    id: str
    name: str
    fqbn: str
    breakout: Breakout
    chip: str
    lcsc: str = Field(pattern=r"^(C\d+|C_TODO)$")
    jlcpcb_class: Literal["basic", "extended", "TODO"]
    pins: BoardPins
    sources: list[Cited] = Field(min_length=1)


def load_board(board_id: str = DEFAULT_BOARD) -> Board:
    return Board.model_validate(yaml.safe_load((BOARDS_DIR / f"{board_id}.yaml").read_text()))


def load_module(path: Path) -> Module:
    return Module.model_validate(yaml.safe_load(path.read_text()))


def load_all() -> dict[str, Module]:
    return {p.stem: load_module(p) for p in sorted(MODULES_DIR.glob("*.yaml"))}
