# Design sweep: every library combo builds, compiles and passes review
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/design-sweep

**Changed:**
- `builder/firmware.py`: on/off readings (digitalRead: PIR, button) drive the alarm directly
  (`if (x == HIGH)`) when there's no usable threshold, instead of calibration mode that never
  fires. A threshold without `reading` picks the first reading in its unit. Trigger rule is
  public (`pick_trigger`) and the Reviewer reuses it. analogRead/digitalRead readings are
  `int`, printed with `DEC` (print(int, 0) would print a raw byte); the NAN comment only for
  float readings. Display blocks are re-indented by brace depth. Notes are user-facing and
  plural-aware ("D1, D2 turn on"). Parts whose signal pins couldn't be wired (Uno out of pins)
  get a TODO comment instead of raising `FirmwareError`.
- `reviewer/checks.py`: new `i2c_address_conflict` warning (two parts on the same effective
  address, e.g. two SHT31s at 0x44 or two OLEDs at 0x3C). BOM line -> part choice mapping is
  positional (falls back to unique role), so two parts with the same role are still checked.
  `module_pins_wired` says "Not enough free Arduino Uno R3 pins for ..." when the pool is full.
  `threshold_missing` uses `pick_trigger` and speaks to the user. "Not compiled" warning says
  how to compile (`./scripts/arduino_setup.sh`).
- `builder/compile.py`: default timeout 200 s (Concierge waits 240 s for the Builder).
- `builder/bom.py`: board line's PCB chip reads "ATmega328P (bare chip for a custom PCB;
  prototype: buy the Arduino Uno R3 board)" since C33901 is the bare chip.
- New `builder/tests/test_design_sweep.py`: all module pairs (same-module pairs included),
  threshold on/off, same-role variant, no compile (always on, iterates `load_all()`, so new
  modules are covered automatically). `SWEEP=1 uv run pytest builder/tests/test_design_sweep.py`
  also compiles singles, pairs, 30 sampled triples and the all-modules design.

**Broken / known issues:**
- Two SSD1306s: also run out of RAM at runtime (2 x 1 KB buffer on a 2 KB Uno); only the
  address-conflict warning flags it.
- `is_binary`/`is_integer` infer type from the `expr` prefix; a `Reading.kind` field in
  `library/schema.py` would be cleaner.
- Pin shortage is a builder error, so the pipeline retries twice and then fails with a clear
  message (correct: the design really doesn't fit).

**Next:** (B) add `Reading.kind` (`binary`/`int`/`float`) to the library schema and switch
firmware.py to it; (A) render `Firmware.notes` prominently, since they now explain how the alarm works.
