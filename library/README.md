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
gotchas:                             # things that bite people; each with a source or "(unverified)"
  - text: "..."
    source: "..."
datasheet:
  path: TODO                         # library/datasheets/<file>.pdf once added
  url: TODO
key_specs:                           # every value cites a datasheet page
  - {name: supply_voltage_range, value: TODO, unit: V, page: null}
```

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
