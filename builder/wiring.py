"""Pin assignment: one WiringRow per module pin, pins taken from the board file.

Owner B. Pure and deterministic: same inputs, same rows (in module pinout order).

- power/ground -> 5V/GND rails.
- i2c -> the board's SDA/SCL, shared (nets SDA/SCL); A4/A5 leave the analog pool.
- spi mosi/miso/sck -> the board's hardware SPI pins, shared (nets MOSI/MISO/SCK);
  spi cs -> one free digital pin per part. When any part uses SPI, SS/MOSI/MISO/SCK
  (D10-D13 on the Uno) leave the digital and pwm pools before anything is assigned.
- uart/onewire -> free digital pins (never the USB serial pins D0/D1). Each uart row's
  board_pin is the Uno pin the module pin is wired to: the module's tx feeds the
  sketch's SoftwareSerial RX and vice versa.
- analog/digital/pwm -> the next free pin of that pool. Pools share `used`.
A pool that runs out leaves the pin unwired (the Reviewer flags it) rather than crash.
"""

from __future__ import annotations

from builder.bom import parts
from library.schema import Board, Module
from shared.schemas import BomLine, PartChoice, WiringRow

I2C_FUNCTIONS = {"i2c_sda", "i2c_scl"}
SPI_BUS = {"mosi": "MOSI", "miso": "MISO", "sck": "SCK"}  # role -> shared net
DIGITAL_FUNCTIONS = {"spi", "uart", "onewire"}  # per-part pins (spi: cs only) from the digital pool


def _uses(modules: list[Module], functions: set[str]) -> bool:
    return any(p.function in functions for m in modules for p in m.pinout)


def assign_wiring(
    bom: list[BomLine],
    part_choices: list[PartChoice],
    modules: dict[str, Module],
    board: Board,
) -> list[WiringRow]:
    pairs = parts(bom, part_choices, modules)
    pins = board.pins
    mods = [m for _, m in pairs]
    i2c_pins = {pins.i2c_sda, pins.i2c_scl} if _uses(mods, I2C_FUNCTIONS) else set()
    spi_pins = (
        {pins.spi_ss, pins.spi_mosi, pins.spi_miso, pins.spi_sck} if _uses(mods, {"spi"}) else set()
    )
    bus = {"mosi": pins.spi_mosi, "miso": pins.spi_miso, "sck": pins.spi_sck}
    pools = {
        "analog": [p for p in pins.analog if p not in i2c_pins],
        "digital": [p for p in pins.digital if p not in pins.serial and p not in spi_pins],
        "pwm": [p for p in pins.pwm if p not in spi_pins],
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
            net = f"{line.ref}_{pin.pin}"
            if fn == "power":
                board_pin, net = "5V", "5V"
            elif fn == "ground":
                board_pin, net = "GND", "GND"
            elif fn == "i2c_sda":
                board_pin, net = pins.i2c_sda, "SDA"
            elif fn == "i2c_scl":
                board_pin, net = pins.i2c_scl, "SCL"
            elif fn == "spi" and pin.role in SPI_BUS:
                board_pin, net = bus[pin.role], SPI_BUS[pin.role]
            else:
                board_pin = take("digital" if fn in DIGITAL_FUNCTIONS else fn)
            if board_pin is None:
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
