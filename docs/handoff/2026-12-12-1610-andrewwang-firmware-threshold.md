# Plant alarm: spec threshold or calibration mode, no more THRESHOLD 0.0
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/firmware-threshold (needs #33 first)

**Changed:**
- shared (#33, separate PR): `Threshold{value, unit, direction, reading?}`, `Spec.threshold`
  (default None), `Firmware.notes`, SCHEMA_VERSION 0.1.3. This branch merges it in.
- `builder/firmware.py`: `generate_firmware(..., threshold=)`. A threshold whose unit
  matches the trigger reading becomes `const float THRESHOLD = <value>;` with `>`/`<`
  from `direction`. With none (or wrong unit/reading) the sketch is in calibration mode:
  no number, `// #define THRESHOLD <your value>`, alarm off under `#ifndef THRESHOLD`,
  readings on Serial, and a "Calibrate first: ..." entry in `Firmware.notes`.
- `builder/core.py`: one line passes `state.questioner.spec.threshold` (agreed with the
  builder-retry-feedback session; whoever merges second keeps both).
- `library/`: optional `Reading.calibrate` (cited how-to); soil sensor's moisture reading
  has one from the DFRobot SEN0193 wiki gotcha (OK'd by the library-gaps session).
- `reviewer/checks.py`: `threshold_missing` (warning, team questioner) after the ideator
  stage when a sensor drives an actuator and the spec has no usable threshold.

**Broken / known issues:** Nobody fills `spec.threshold` yet, so plant_alarm always gets
calibration mode + the warning. `render_package` doesn't show `firmware.notes` yet.

**Next:** A: Questioner/Ideator fill `spec.threshold` from the prompt or ask for it;
`render_package` shows `firmware.notes` and drops "Demo data (fixture ...)" for library
designs.
