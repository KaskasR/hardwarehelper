# Library: soil sensor pinned to DFRobot SEN0193
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/library-module-picks

**Changed:**
- `capacitive_soil_moisture.yaml` is now the DFRobot SEN0193 (buy link
  dfrobot.com/product-1385.html). Chip TLC555CDR, read from the component properties in
  DFRobot's schematic v1.0 PDF. `lcsc: C6986` (TI, SOIC-8, Extended, in production, in
  stock), re-verified on lcsc.com and jlcpcb.com. Pin order GND/VCC/output from the
  schematic net list; `AOUT` name kept for the plant_alarm fixture. Three gotchas quoted
  from DFRobot's wiki (not waterproof above the line, inverse output, calibrate per unit).
- `active_buzzer.yaml` and `ssd1306_oled.yaml`: still `C_TODO`, comments now list what was
  checked so nobody repeats the search.
**Broken / known issues:**
- Buzzer: no vendor names the buzzer part. Seeed Grove Buzzer is documented active but is
  4-pin (SIG/NC/VCC/GND) and its schematic gives no MPN.
- SSD1306: no in-stock 0.96in 128x64 SSD1306 panel on LCSC. Only SSD1315 panels are in
  stock (e.g. C18723026); untested with Adafruit SSD1306.
- SEN0193 output range: wiki says 0-3.0V, store page says 1.2-2.5V; both are recorded
  in `logic_voltage`, so the key_spec stays TODO (no datasheet page to cite).
**Next:** B: if the team wants a PCB display part, test an SSD1315 panel with the
Adafruit SSD1306 library before adopting C18723026.
