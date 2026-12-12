"""Validation model for library/modules/*.yaml. See library/README.md for the format.

Owner B. Pure: file reads only.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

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


class Pin(_M):
    pin: str
    function: Signal  # same names as WiringRow.signal, so the Builder can wire by function


class Datasheet(_M):
    path: str
    url: str


class KeySpec(_M):
    name: str
    value: str | float | int  # TODO until cited
    unit: str | None
    page: int | None = Field(ge=1)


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


class BoardPins(_M):
    """Pin names as used in WiringRow.board_pin."""

    digital: list[str]
    analog: list[str]
    pwm: list[str]
    i2c_sda: str
    i2c_scl: str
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
