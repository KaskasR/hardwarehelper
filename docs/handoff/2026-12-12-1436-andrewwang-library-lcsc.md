# Library: confirmed LCSC numbers
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/library-lcsc

**Changed:**
- `library/boards/arduino_uno.yaml`: `lcsc: C33901` (ATMEGA328P-PU, DIP-28, JLCPCB Extended).
  The package is from the official Uno Rev3 Eagle files (ZU4 = ATMEGA328P-PU, DIL28-3).
  SMD alternative ATMEGA328P-AU = C14877 is noted in a comment. Two new `sources` entries.
- `library/modules/sht31.yaml`: `lcsc: C80862` (SHT31-DIS-B2.5kS, DFN-8, Extended).
- `ssd1306_oled`, `active_buzzer`, `capacitive_soil_moisture`: stay `C_TODO`, each with
  a reason comment and candidate C-numbers for a later part-selection task.
- `library/README.md`: new "LCSC numbers" section (bare chip, same-line source comment).
- `library/tests/test_lcsc_citations.py`: a real C-number must cite an lcsc.com/jlcpcb.com
  URL, and no C-number may repeat across files.
Each filled number was found by one agent and re-checked from scratch by another, on
fetched jlcpcb.com pages (lcsc.com too for C33901). No numbers come from memory.

**Broken / known issues:**
- No Basic-class parts: both filled numbers are JLCPCB Extended.
- lcsc.com product pages often don't load without a browser; jlcpcb.com/partdetail does.
- Soil moisture: DFRobot's SEN0193 v1.0 schematic names TLC555CDR (C6986), but only if
  the entry is pinned to that module; generic clones differ. Nobody has looked at the
  schematic PDF itself yet.
- SSD1306 is sold as panels only (e.g. C194313, 0.96in 128x64). `lcsc` is the bare chip.

**Next:** B: choose concrete buzzer/soil modules (buy_link + chip), then fill their
numbers; decide whether the SSD1306 PCB side should be a panel part.
