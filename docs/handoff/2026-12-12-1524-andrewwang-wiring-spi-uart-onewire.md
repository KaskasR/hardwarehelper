# Wiring for SPI, UART and OneWire pins
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/wiring-spi-uart-onewire

**Changed:**
- `library/schema.py`: `Pin.role` (`mosi|miso|sck|cs` required for spi, `rx|tx` required for
  uart, which means the module's own pin; `data` optional for onewire; no other function
  may have one). `BoardPins` gains `spi_mosi/spi_miso/spi_sck/spi_ss`. In
  `library/boards/arduino_uno.yaml` they are D11/D12/D13/D10, cited from arduino:avr 1.8.8
  `variants/standard/pins_arduino.h` lines 38-41. The README has a new section,
  "SPI, UART and OneWire pins".
- `builder/wiring.py` wires these pins:
  - SPI mosi/miso/sck go to D11/D12/D13, shared, with nets MOSI/MISO/SCK.
  - SPI cs, uart and onewire each get a free digital pin (never D0/D1), net `<REF>_<PIN>`.
  - If any part uses SPI, D10-D13 are taken out of the digital and pwm pools.
  - Wiring for the fixture designs is unchanged.
- `builder/firmware.py`: onewire, uart and SPI cs rows now get a `<REF>_<PIN>_PIN` constant
  and a `{PIN_<NAME>}` placeholder. mosi/miso/sck get none (hardware SPI). The fixture
  sketches are byte-identical to before.
- `reviewer/checks.py`:
  - `UNWIRED_FUNCTIONS` is removed, so `module_pins_wired` checks every pin.
  - `pins_capable` checks SPI bus pins against the board's SPI pins.
  - `pins_capable` allows cs, uart and onewire only on digital pins that aren't serial.
  - An existing check already catches two parts sharing one non-bus pin ("Pin X is used twice").
- Tests cover all of the above with synthetic modules. A synthetic SPI design, a OneWire
  design and an SPI+OneWire+UART design each compiled with arduino-cli.

**Broken / known issues:**
- Any library YAML that has a `spi` or `uart` pin with no `role` now fails validation.
- A Uno running SPI is the master, so D10 (SS) is kept free and never handed out as a cs pin.
- No library module uses spi, uart or onewire yet.

**Next (B):**
- Add a DS18B20 module (onewire) and an SPI module (e.g. an SD card or MAX31855). Both need
  their OneWire / DallasTemperature / SPI-device libraries pinned in
  `fixtures/arduino-libs.txt`, which is co-owned.
- UART snippets should use `SoftwareSerial {OBJ}_ss({PIN_TX}, {PIN_RX});`: the module's TX
  pin is the sketch's RX.
