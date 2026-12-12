# Builder generates firmware from the design; sketch/wiring mismatch is now an error
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/firmware-gen-v2

**Changed:**
- `builder/firmware.py` (new, pure): builds one Uno sketch from BOM + wiring + part
  choices + each module's `firmware:` snippet (includes, globals, setup, readings,
  display `show`, actuator `alarm_on/off`). One `const uint8_t <REF>_<PIN>_PIN` per
  digital/analog/pwm wiring row, so sketch pins come from the wiring table. Firmware
  `source` is `LIBRARY`. With no part choices the fixture sketch is still used.
- `library/`: `firmware:` snippets for sht31, ssd1306_oled, active_buzzer,
  capacitive_soil_moisture; `FirmwareSnippet`/`Reading` in `library/schema.py`;
  format documented in `library/README.md`.
- `reviewer/checks.py`: `sketch_matches_wiring` is an **error** for generated firmware
  (Builder retry) and stays a warning for canned FIXTURE sketches (a retry can't fix them).
- `builder/core.py`: quote note is now "Some prices unknown (no LCSC data)."
- Tests: `builder/tests/test_firmware.py`, `test_firmware_compile.py` (both fixtures'
  generated sketches compile with arduino-cli for arduino:avr:uno; skipped without
  arduino-cli), Reviewer tests for error/warning severity and for generated sketch pins
  == wiring signal pins on both fixtures.
- Ported from the old `andrewwang/firmware-gen` (dbef5af) onto main; no new Arduino
  libraries, so `fixtures/arduino-libs.txt` is unchanged.

**Broken / known issues:**
- Plant alarm: `THRESHOLD` is a marked placeholder (0.0) and the raw soil reading is
  always above it, so the buzzer always sounds until someone calibrates it (the sketch
  says how). No value is invented.
- Active-buzzer polarity (active-high) is assumed and unverified (see its gotchas).
- `python -m pipeline` shows "Sketch was not compiled in this run" until the compile
  step is wired into `resume_async` (#12, Kasra reviewing).

**Next:** B: rebuild `andrewwang/lcsc-client` on main. A+B: decide how compile and LCSC
pricing plug into the `resume_async` transport.
