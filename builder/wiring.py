"""Pin assignment: one WiringRow per module pin, pins taken from the board file.

Owner B. Pure and deterministic: same inputs, same rows.
"""

from __future__ import annotations

from builder.bom import parts
from library.schema import Board, Module
from shared.schemas import BomLine, PartChoice, WiringRow

I2C_FUNCTIONS = {"i2c_sda", "i2c_scl"}


def _uses_i2c(modules: list[Module]) -> bool:
    return any(p.function in I2C_FUNCTIONS for m in modules for p in m.pinout)


def assign_wiring(
    bom: list[BomLine],
    part_choices: list[PartChoice],
    modules: dict[str, Module],
    board: Board,
) -> list[WiringRow]:
    pairs = parts(bom, part_choices, modules)
    pins = board.pins
    i2c_pins = {pins.i2c_sda, pins.i2c_scl} if _uses_i2c([m for _, m in pairs]) else set()
    pools = {
        "analog": [p for p in pins.analog if p not in i2c_pins],
        "digital": [p for p in pins.digital if p not in pins.serial],
        "pwm": list(pins.pwm),
    }
    used: set[str] = set()  # shared across pools: D3 taken as digital is gone for pwm too

    def take(pool: str) -> str | None:
        for p in pools[pool]:
            if p not in used:
                used.add(p)
                return p
        return None  # pool exhausted: leave the pin unwired rather than crash

    rows: list[WiringRow] = []
    for line, m in pairs:
        for pin in m.pinout:
            fn = pin.function
            if fn == "power":
                board_pin, net = "5V", "5V"
            elif fn == "ground":
                board_pin, net = "GND", "GND"
            elif fn == "i2c_sda":
                board_pin, net = pins.i2c_sda, "SDA"
            elif fn == "i2c_scl":
                board_pin, net = pins.i2c_scl, "SCL"
            elif fn in pools:
                board_pin = take(fn)
                if board_pin is None:
                    continue
                net = f"{line.ref}_{pin.pin}"
            else:
                # spi / uart / onewire: not supported yet, so the pin is left unwired and
                # the Reviewer is expected to flag it.
                continue
            rows.append(
                WiringRow(
                    net=net,
                    board_pin=board_pin,
                    part_ref=line.ref,
                    part_pin=pin.pin,
                    signal=fn,
                    source="LIBRARY",
                )
            )
    return rows
