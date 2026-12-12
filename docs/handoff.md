# Handoff log

Every PR adds an entry **at the top** (just below the template). Each session starts by
reading the last 5 entries. Keep entries short and concrete.

<!-- Template: copy below this line, newest entry goes directly under the template.

## YYYY-MM-DD · <name> · <branch>
**Changed:** what this PR did (files/folders).
**Broken / known issues:** what doesn't work yet, flaky tests, TODOs you added.
**Next:** the most useful next task, and who it's for.

-->

## 2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/builder-from-library
**Changed:** Builder builds the BOM, datasheet facts and wiring from `ideator.part_choices`
+ `library/` + the board file (new `builder/bom.py`, `builder/wiring.py`); `core.run`
falls back to fixtures only when there are no part choices. Refs: board `U1`, then
`<ref_prefix><n>` (U from 2). Pins: rails 5V/GND, I2C on the board's SDA/SCL (A4/A5),
analog/digital/PWM from one shared pool (A4/A5 reserved when I2C is used, D0/D1 skipped).
Quotes built from the library are labelled `LIBRARY` (were mislabelled `LIVE`).
**Broken / known issues:**
- Firmware is still the fixture sketch: plant_alarm's buzzer is wired to D2, the sketch says 8
  (Reviewer warning once the reviewer-checks PR lands). Generated firmware fixes this.
- SPI/UART/OneWire pins are not wired yet; power always goes to 5V (logic voltages unverified).
- For Kasra: the package header still says "Demo data (fixture …)" though BOM/wiring now
  come from the library (`concierge/core.py` `render_package`).
**Next:** B: generated firmware from wiring + library snippets; LCSC lookup.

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
