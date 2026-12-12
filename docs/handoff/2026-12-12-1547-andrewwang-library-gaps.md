# Library: concrete boards for SHT31, SSD1306 and the buzzer
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/library-gaps

**Changed:** (library/modules only)
- `sht31.yaml`: Adafruit 2857 (STEMMA QT), with a buy link. From the schematic: no
  regulator, 10K I2C pull-ups to VIN (5V-safe on the Uno), ADDR pulled down (0x44, SJ1 or
  ADDR to VIN for 0x45).
- `ssd1306_oled.yaml`: DFRobot DFR0486, with a buy link. Vendor docs name SSD1306; 3.3V
  LDO + 2N7002 level shifters, so 5V-safe. The address is fixed at 0x3C (SA0 strapped
  low); the fixture's 0x3C matches.
- `active_buzzer.yaml`: Iduino SE047 (manual: active, 5V, sounds on HIGH, so the
  firmware's active-high assumption is now sourced). Its signal pin is labelled IN; I/O
  is kept for the fixture.
**Broken / known issues:**
- SSD1315 panel C18723026: Adafruit SSD1306's begin() sends DBh 40h, and display()
  sends a page end of FFh. Both are prohibited in the SSD1315 table, so the PCB-side lcsc
  stays C_TODO. Bench-test with DBh 30h first.
- SE047 has no buy link (only a Conrad-hosted manual). SEN0193 output range is still
  unresolved (DFRobot wiki 0-3.0V vs store 1.2-2.5V).
**Next:** none on these entries unless hardware testing shows a problem.
