# Library: servo_sg90 and ds18b20 modules
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/library-servo-ds18b20

**Changed:**
- `library/modules/servo_sg90.yaml`: TowerPro SG90 on the Servo library (pwm). Specs are
  cited from the SG90 datasheet, the API from Servo 1.3.0 source lines. The alarm moves
  it 0 -> 90 degrees.
- `library/modules/ds18b20.yaml`: DFRobot DFR0024 (4.7K pull-up on board), using the
  onewire wiring from #32. `lcsc: C9753` (DS18B20+, Maxim, TO-92, Extended), confirmed on
  jlcpcb.com and lcsc.com. Reading:
  `(requestTemperatures(), getTempCByIndex(0))`.
- `fixtures/arduino-libs.txt` (co-owned): `Servo@1.3.0`, `OneWire@2.3.8`,
  `DallasTemperature@4.1.0`. CI and the Dockerfile install these through
  arduino_setup.sh.
- `builder/tests/test_module_designs.py`: both modules are built, reviewed and compiled.
**Broken / known issues:**
- Servo: `attach(pin)` maps 0-180 to 544-2400us, wider than the SG90's 1-2ms (gotcha
  added). The SG90 datasheet states no supply current. The buy link wasn't fetched (429).
- Servo library takes Timer1: analogWrite on D9/D10 stops working (gotcha).
- DS18B20 datasheet cited is Maxim REV 042208 (the analog.com copy wouldn't download).
**Next:** none.
