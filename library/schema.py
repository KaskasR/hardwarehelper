"""Validation model for library/modules/*.yaml. See library/README.md for the format.

Owner B. Pure: file reads only.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

MODULES_DIR = Path(__file__).resolve().parent / "modules"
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
    function: str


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


def load_module(path: Path) -> Module:
    return Module.model_validate(yaml.safe_load(path.read_text()))


def load_all() -> dict[str, Module]:
    return {p.stem: load_module(p) for p in sorted(MODULES_DIR.glob("*.yaml"))}
