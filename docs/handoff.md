# Handoff log

Every PR adds an entry **at the top** (just below the template). Each session starts by
reading the last 5 entries. Keep entries short and concrete.

<!-- Template: copy below this line, newest entry goes directly under the template.

## YYYY-MM-DD · <name> · <branch>
**Changed:** what this PR did (files/folders).
**Broken / known issues:** what doesn't work yet, flaky tests, TODOs you added.
**Next:** the most useful next task, and who it's for.

-->

## 2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/reviewer-prices
**Changed:** Three new Reviewer **warnings** after the builder stage (`reviewer/checks.py`,
registered in `reviewer/core.py`): `lcsc_unknown` (BOM line still `C_TODO`),
`price_missing` (has a C-number but no `unit_price_usd`; C_TODO lines are left to
`lcsc_unknown`), `out_of_stock` (known `stock` below `qty`, 0 included). One warning per
check listing the refs, so missing data never burns Builder retries. Tests in
`reviewer/tests/test_checks.py`. Stacked on `reviewer-checks` (#7).
**Broken / known issues:** Every run warns `lcsc_unknown` until library C-numbers are
filled, and `price_missing` until the LCSC API key is active.
**Next:** B: fill verified LCSC numbers in `library/` (S1); merge `lcsc-client`.

## 2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/reviewer-checks
**Changed:** New Reviewer checks. After ideator: `parts_in_library` (error). After builder:
`parts_powered`, `pins_capable`, `module_pins_wired`, `libraries_pinned` (errors);
`logic_voltage_unverified`, `sketch_matches_wiring` (warnings). Pin facts come from
`library/boards/arduino_uno.yaml` via `load_board()`, modules via `load_all()`.
**Broken / known issues:**
- `sketch_matches_wiring` only sees constants named `*PIN*`; it warns on plant_alarm
  (sketch says 8, Builder wires D2) until firmware is generated. Promote to error after.
- `logic_voltage_unverified` warns on every run until modules cite logic levels that
  don't say "unverified". `module_pins_wired` maps BOM lines to part choices by `role`.
**Next:** 3.3V-vs-5V logic error and pin-count check once logic voltages are cited.

## 2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/library-contract
**Changed:** `library/schema.py`: `Pin.function` is now `shared.schemas.Signal` (same names
as `WiringRow.signal`); optional `ref_prefix` (default `U`) names BOM refs; new `Board`
model + `load_board()`. New `library/boards/arduino_uno.yaml` with Uno pin facts cited from
the installed arduino:avr 1.8.8 core. New stub modules `capacitive_soil_moisture` and
`active_buzzer` (uncited fields `TODO`), so every fixture `module_id` exists in the library.
**Broken / known issues:**
- New module pin names come from the plant_alarm fixture; verify against real modules.
- `scripts/arduino_setup.sh` runs `core update-index` but not `lib update-index`; on a
  machine with a stale library index the pinned GFX 2.0.1 is "not found". Fix: run
  `arduino-cli lib update-index` first (co-owned script, not changed here).
**Next:**
- B: Builder parts list + wiring from `ideator.part_choices` + library + board; Reviewer
  checks against `load_board()`; cite library specs.
- A: the Ideator should only emit `module_id`s that exist in `library/modules/`.

## 2026-12-12 · KaskasR (with Claude Code) · chore/scaffold
**Changed:** Initial repo scaffold. uv project (Python 3.12, uagents 0.26.1,
uagents-core 0.4.12, pydantic 2). `shared/` schemas + `apply_result` ownership rule,
transport messages, env config. Five team folders with pure `core.py` (fixture data)
and thin `agent.py`. Concierge implements the Chat Protocol (imports verified against
the Fetch.ai Innovation Lab docs, AgentChatProtocol 0.3.0). Reviewer checks: duplicate
I2C address, pin used twice, unknown pin/ref, setup/loop present, compile status.
`pipeline.py` with 2-retry rule. Fixtures `temp_oled` and `plant_alarm`, both sketches
compile for the Uno with arduino-cli 1.6.0. Library format + SSD1306/SHT31 entries.
CI, CODEOWNERS, PR template, Dockerfile.
**Broken / known issues:**
- All data is FIXTURE: `C_TODO` part numbers, no prices, no datasheet values.
- Concierge runs `pipeline.run()` in-process instead of messaging the team agents.
- Builder never compiles (`compile_status="not_run"`, shows as a Reviewer warning).
- Reviewer TODOs: library-membership, voltage, power/ground-per-part, sketch-vs-wiring checks.
- Dockerfile not built yet (no Docker locally). Agents not yet registered on Agentverse.
- SSD1306 address in temp_oled assumed 0x3C (library example says 0x3D for 128x64); verify on hardware.
**Next:**
- A: Concierge → real Task/Result messaging to team agents; Questioner via ASI:One LLM.
- B: Builder compile step (arduino-cli, outside core.py); LCSC lookup; fill library entries from datasheets.
- Both: deploy to the server, register agents, fill README address table.
