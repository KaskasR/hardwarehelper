# Parts library

The curated set of modules the Ideator may choose from. One YAML file per module in
`library/modules/<module_id>.yaml`; the file stem is the `module_id` used in
`PartChoice.module_id`. Owner B. Format is enforced by `library/schema.py` and its tests.

## The one rule

**Never fill a value from memory.** Every field you can't back with a source stays
`TODO` (strings) or `null` (numbers/pages). Each verified value cites where it came
from: a datasheet page, or a file in the Arduino library's source.

## LCSC numbers

- `lcsc` is the C-number of the **bare chip** (PCB side, decision D3), not the breakout.
- A real value is confirmed only on a fetched lcsc.com or jlcpcb.com page that shows the
  C-number together with the MPN and manufacturer.
- The line carries a trailing comment with what was matched and where:

  ```yaml
  lcsc: C12345  # <MPN> (<manufacturer>, <package>); <lcsc.com or jlcpcb.com URL>, checked YYYY-MM-DD
  jlcpcb_class: basic  # <jlcpcb.com URL>, checked YYYY-MM-DD
  ```

- If no bare-chip listing can be confirmed, keep `lcsc: C_TODO  # C_TODO: <reason>`.
- No C-number may appear in two files. Enforced by `library/tests/test_lcsc_citations.py`.

## Entry format

```yaml
id: ssd1306_oled                     # must equal the file stem
name: SSD1306 128x64 I2C OLED module # human-readable
category: display                    # display | sensor | actuator | input | power | comms
ref_prefix: U                        # optional, default U; BOM refs become <prefix><n>, e.g. BZ1
breakout:
  name: "Generic 0.96in SSD1306 I2C OLED module"   # what you buy for the breadboard
  buy_link: TODO                     # URL, or TODO
chip: SSD1306                        # the IC on the breakout (PCB side)
lcsc: C_TODO                         # bare chip C-number, or C_TODO; see "LCSC numbers"
jlcpcb_class: TODO                   # basic | extended | TODO; see "LCSC numbers"
arduino_library:                     # null if no library is needed
  name: Adafruit SSD1306             # exact Library Manager name
  version: "2.5.18"                  # pinned; must also be in fixtures/arduino-libs.txt
  depends: ["Adafruit GFX Library@2.0.1", "Adafruit BusIO@1.17.4"]
interface: i2c                       # i2c | spi | analog | digital | pwm | onewire | uart
i2c_addresses:                       # [] if not I2C
  - value: "0x3C"
    source: "where this was verified"
logic_voltage: TODO                  # e.g. "3.3V only", "3.3-5V", or TODO
pinout:                              # module header pins, in silkscreen order if known
  - {pin: VCC, function: power}      # function: power | ground | i2c_sda | i2c_scl | digital |
                                     #   analog | pwm | spi | uart | onewire (= WiringRow.signal)
  - {pin: DIN, function: spi, role: mosi}  # role: spi and uart only; see below
gotchas:                             # things that bite people; each with a source or "(unverified)"
  - text: "..."
    source: "..."
datasheet:
  path: TODO                         # library/datasheets/<file>.pdf once added
  url: TODO
key_specs:                           # every value cites a datasheet page
  - {name: supply_voltage_range, value: TODO, unit: V, page: null}
```

## SPI, UART and OneWire pins

These pins carry a `role` (schema-checked; no other function may have one):

| function | role | required | meaning |
|---|---|---|---|
| `spi` | `mosi`, `miso`, `sck`, `cs` | yes | the module pin's SPI role |
| `uart` | `rx`, `tx` | yes | the **module's own** RX or TX pin |
| `onewire` | `data` | no | the 1-Wire data line |

How the Builder (`builder/wiring.py`) wires them on the Uno (pins from the board file):

- **SPI** `mosi`/`miso`/`sck` go to the hardware SPI pins D11/D12/D13 (`spi_mosi`,
  `spi_miso`, `spi_sck`), shared by every SPI part (nets `MOSI`, `MISO`, `SCK`). Each
  part's `cs` gets its own free digital pin (net `<REF>_<PIN>`). When any part uses SPI,
  D10-D13 (D10 is the hardware SS, `spi_ss`) are taken out of the free digital and PWM
  pools before anything else is assigned.
- **UART** pins get two free digital pins, never D0/D1 (the USB serial line), for
  SoftwareSerial: the module's `tx` goes to the pin the sketch reads (SoftwareSerial RX)
  and its `rx` to the pin the sketch writes.
- **OneWire** gets one free digital pin.
- A pool that runs out leaves the pin unwired; the Reviewer's `module_pins_wired` flags it.

Pin constants (`{PIN_<NAME>}`) exist for `cs`, `uart` and `onewire` pins, as for
digital/analog/pwm. `mosi`/`miso`/`sck` get none: the SPI library drives them.

## Firmware snippet (optional `firmware:` block)

`builder/firmware.py` stitches these fragments into one Arduino Uno sketch. A module
without the block still builds: the sketch gets a `// TODO: no firmware snippet` line.
API calls in a snippet should match the pinned library's headers (cite file + lines in a
comment on the `firmware:` line).

```yaml
firmware:
  includes: [Wire.h, Adafruit_SHT31.h]  # deduped across modules, in BOM order
  globals: |                            # object declarations; prefix with {OBJ}_ so two
    Adafruit_SHT31 {OBJ}_sht31;         #   instances of a module get distinct names
  setup: |                              # runs in setup() after Serial.begin(9600)
    {OBJ}_sht31.begin({I2C_ADDRESS});
  readings:                             # sensors: one float per reading each loop
    - {name: temperature, label: Temp, expr: "{OBJ}_sht31.readTemperature()", unit: C, decimals: 1}
      # optional per reading: calibrate: "how to find a threshold (cited source)"
  show_begin: ""                        # displays: once per loop, before the readings
  show: ""                              # displays: once per reading ({LABEL} {VALUE} {UNIT} {DECIMALS})
  show_end: ""                          # displays: once per loop, after the readings
  alarm_on: ""                          # actuators: when the alarm condition is true
  alarm_off: ""                         # actuators: when it is false
```

Placeholders: `{REF}` (BOM ref, `U2`), `{OBJ}` (`u2`, for C++ names), `{I2C_ADDRESS}`
(the part choice's address, else the first cited one), `{PIN_<NAME>}` (the generated
constant for module pin `<NAME>`, upper-cased with non-alphanumerics as `_`, so `I/O` is
`{PIN_I_O}` -> `BZ1_I_O_PIN`). Pin constants come from the wiring table and are declared
as `const uint8_t <REF>_<PIN>_PIN = 2;` (or `A0`); the Reviewer's `sketch_matches_wiring`
only recognizes names containing `PIN`. An unresolved placeholder is an error.

The alarm: if the design has an actuator, it fires while a reading (the spec's
`threshold.reading`, else the first one) is above/below `Spec.threshold`. The threshold is
used only if its unit matches the reading's `unit`. With no usable threshold the sketch
starts in calibration mode: alarm off, readings on Serial, the reading's `calibrate:` text
as instructions, and a commented-out `#define THRESHOLD` for the user to fill in (no
number is invented). The Reviewer's `threshold_missing` warns in that case.
Keep labels and units ASCII (the default display font has no degree sign) and strings
in `F()`; an SSD1306 128x64 frame buffer already takes 1 KB of the Uno's 2 KB SRAM.

## Board

`library/boards/arduino_uno.yaml` holds the Uno's pin facts (digital, analog, PWM, I2C,
serial, power rails), each cited from the installed arduino:avr core. Load it with
`library.schema.load_board()`. The Builder assigns pins from it and the Reviewer checks
against it, so nobody hard-codes pin lists.

## Adding a module

1. Copy an existing YAML, rename to `<module_id>.yaml`, set `id` to match.
2. Fill only what you can cite; leave the rest `TODO` / `null`.
3. If it needs an Arduino library, add the pinned `Name@version` to `fixtures/arduino-libs.txt`.
4. `uv run pytest library` must pass.
