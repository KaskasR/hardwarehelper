# Library: six more no-library modules
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/library-more-modules

**Changed:** new `library/modules/` entries, all `arduino_library: null` (core functions only),
each with a firmware snippet, VCC/GND pins and vendor citations:
- `hc_sr04_ultrasonic` (Elecfreaks HC-SR04; SparkFun-hosted datasheet p.1-3): reading `Dist`
  in cm via `{OBJ}_distance_cm()` (10 us trigger, `pulseIn` with 30 ms timeout -> NAN, us/58).
- `potentiometer_module` (Seeed Grove Rotary Angle Sensor, category `input`): `Knob` raw 0-1023.
- `sound_sensor_module` (Keyestudio KS0035, analog): `Sound` raw.
- `water_level_sensor` (Keyestudio KS0048, analog traces): `Water` raw, with a `calibrate:` text.
- `vibration_motor_module` (DFRobot DFR0440, actuator, ref `M`): active-high per the schematic
  (8050 NPN low-side driver, flyback diode).
- `tilt_switch_module` (DFRobot DFR0028, digital): `Tilt` 1 = tilted. Chosen over a flame
  sensor because DFRobot's flame sensor (DFR0076) is analog-only with no stated polarity.

`builder/tests/test_module_designs.py` now covers all 11 basic modules (Reviewer builder
checks + arduino:avr:uno compile). `uv run pytest`: 463 passed.

**Broken / known issues:** every new module has `lcsc: C_TODO` (vendors name no bare part),
`jlcpcb_class: TODO`, `datasheet.path: TODO`. Vendor-wiki modules keep `key_specs` values TODO
(no page numbers); the cited values are in `logic_voltage`/gotchas. Pin names VCC/GND are ours
where the docs show them only in images (noted in each pinout comment). The water sensor is
wired straight to 5V; the anti-corrosion advice (power it from a GPIO only while reading) is a
gotcha only, since the generator can't express a GPIO-powered pin.

**Next (B):** confirm silkscreens on real boards; consider `ref_prefix: RV` for the
potentiometer; a flame sensor module with a documented digital output; servo_sg90/ds18b20 are
owned by other sessions.
