# Changelog

Add new lines under **Unreleased** (don't edit other lines; avoids merge conflicts).

## Unreleased

- Library: confirmed LCSC numbers for the Uno (C33901) and SHT31 (C80862), with cited sources; others stay C_TODO with reasons.
- Library: SHT31 and SSD1306 carry page-cited datasheet specs.
- Ideator writes uncovered spec items to `ideator.uncovered` and uses the shared ASI:One client.
- Ideator picks parts from the parts library with the ASI:One LLM (fixture fallback without a key).
- Builder: BOM, datasheet facts and wiring are built from the parts library and Uno board file.
- Reviewer: warnings for BOM lines with no LCSC number, no price, or not enough stock.
- Reviewer: library-aware checks (parts in library, power/ground, pin capability, module pins wired, pinned libraries) plus logic-voltage and sketch-vs-wiring warnings.
- Library: Uno board pin file, soil-moisture and buzzer modules, typed pin functions.
- Builder compiles firmware with arduino-cli (`builder/compile.py`), called from the Builder agent.
- Questioner builds the spec with the ASI:One LLM (fixture fallback without a key).
- Concierge strips leading `@mentions` that ASI:One adds to chat messages.

## v0.1.0 — 2026-12-12

- Repo scaffold: uv project (Python 3.12), shared schemas with section ownership
  (`apply_result`), uAgents transport messages, env-based config with dev name suffixes.
- Five team folders (concierge, questioner, ideator, builder, reviewer), each with a pure
  `core.py` returning fixture data and a thin uAgent wrapper; Concierge speaks the Agent
  Chat Protocol (mailbox, published manifest).
- Reviewer checks: duplicate I2C addresses, pin used twice, unknown pins/refs, sketch
  structure; other checks stubbed with TODOs.
- `pipeline.py` runs the full flow in-process with the 2-retry rule.
- Fixtures `temp_oled` and `plant_alarm` with Uno sketches that compile.
- Parts library format plus SSD1306 and SHT31 entries (unverified fields left TODO).
- CI (ruff, pytest, pipeline smoke test, arduino-cli compile), CODEOWNERS, PR template,
  Dockerfile and deploy notes.
