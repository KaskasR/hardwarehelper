# Library: five basic modules (relay, PIR, button, LED, LDR)
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/library-basic-modules

**Changed:**
- New `library/modules/`: `relay_module.yaml` (DFRobot DFR0017), `pir_motion_sensor.yaml`
  (Adafruit 189, BISS0001), `push_button.yaml` (Seeed Grove - Button), `led.yaml`
  (DFRobot DFR0021-W), `photoresistor_module.yaml` (Keyestudio KS6026). None needs an Arduino
  library; all use the existing digital/analog wiring paths and have power + ground pins.
  Every filled value cites a vendor page, wiki or PDF page; the rest is TODO/null or "(unverified)".
- New `builder/tests/test_module_designs.py`: one design per module (+ SHT31 for the
  actuators), asserts no Reviewer builder-check errors, and compiles for arduino:avr:uno
  (skipped without arduino-cli). All pass locally.

**Broken / known issues (TODO left per module):**
- All five: `lcsc: C_TODO` (reason in comment), `jlcpcb_class: TODO`, `datasheet.path: TODO`.
- relay_module: key_specs coil_voltage, coil_current, contact_rating_ac TODO; chip is the
  Omron G5LA family only (no full MPN). Flyback diode, coil current and mains-safety
  gotchas are "(unverified)" (the schematic/datasheet PDFs are images). DFRobot's pages
  disagree on contact ratings. Control pin is `D` (vendor name), not `IN`. Silkscreen unverified.
- pir_motion_sensor: key_spec supply_current TODO. Chip BISS0001 comes from a general learn-guide
  statement, not product 189's BOM. Pin names are ours (pad order GND/OUT/VCC is cited).
- push_button: chip TODO; key_specs supply_voltage_range, electrical_life TODO. Grove NC pin
  left out of pinout. Pull-down and debounce gotchas "(unverified)".
- led: chip TODO (schematic names no D1/Q1 parts); key_specs supply_voltage_range,
  supply_current TODO. The schematic is for the -Y variant. The store page and the wiki
  disagree on pin order.
- photoresistor_module: buy_link TODO, chip TODO (no LDR part named), key_spec
  supply_voltage_range TODO. Both gotchas (raw not lux, direction) "(unverified)". Output pin is `S`.

**Next:** B: look up LCSC numbers for the bare parts once MPNs are known (Grove Button
schematic zip, DFR0017 datasheet PDF via OCR). Ideator (A): new module ids are available to the catalog.
