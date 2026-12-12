# Handoff log

Every PR adds an entry **at the top** (just below the template). Each session starts by
reading the last 5 entries. Keep entries short and concrete.

<!-- Template: copy below this line, newest entry goes directly under the template.

## YYYY-MM-DD · <name> · <branch>
**Changed:** what this PR did (files/folders).
**Broken / known issues:** what doesn't work yet, flaky tests, TODOs you added.
**Next:** the most useful next task, and who it's for.

-->

## 2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/builder-compile
**Changed:** New `builder/compile.py`: `compile_firmware(fw)` writes the sketch to a temp
folder, runs `arduino-cli compile --fqbn arduino:avr:uno`, and returns a copy with
`compile_status` ("ok"/"failed") and `compiler_output` (last 4000 chars) filled in. If
arduino-cli is missing, the status stays "not_run" (Reviewer warning, no retries).
`builder/agent.py` calls it after `core.run` (via `asyncio.to_thread`). `core.py` is still pure.
Tests in `builder/tests/test_compile.py`.
**Broken / known issues:**
- Compile tests skip when arduino-cli isn't on PATH, which includes the CI python job.
- `compile_firmware` doesn't install libraries; run `scripts/arduino_setup.sh` first.
  (On B's machine `temp_oled` currently fails: Adafruit SHT31 is missing and GFX is 2.0.0,
  not the pinned 2.0.1. That's an environment problem, not a code problem.)
- `pipeline.py` doesn't compile yet, so in-process runs still show `not_run`.
**Next:**
- Co-owned: `pipeline.py` should call `builder.compile.compile_firmware` on the builder
  firmware right after the builder step, before the Reviewer check (also fixes the Concierge path).
- B: Builder BOM + wiring from `ideator.part_choices` + library (add soil-moisture and buzzer modules); then LCSC lookup.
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
