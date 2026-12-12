# Handoff log

Every PR adds an entry **at the top** (just below the template). Each session starts by
reading the last 5 entries. Keep entries short and concrete.

<!-- Template: copy below this line, newest entry goes directly under the template.

## YYYY-MM-DD · <name> · <branch>
**Changed:** what this PR did (files/folders).
**Broken / known issues:** what doesn't work yet, flaky tests, TODOs you added.
**Next:** the most useful next task, and who it's for.

-->

## 2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/pipeline-compile
**Changed (co-owned, needs Kasra's review):** `pipeline.py`'s builder stage is now
`build_and_compile`: `builder_core.run`, then `compile_firmware`. Every builder run
(including retries) compiles, so a failed compile goes back to the Builder via the
Reviewer, and the CLI/Concierge show `compile: ok`. Two tests in `tests/test_pipeline.py`.
Merged with #22: in-process runs (`resume`) use `build_and_compile`; the agent transport
doesn't need it, because `builder/agent.py` already compiles. `test_stop_after_and_resume_equal_full_run`
now ignores `firmware.compiler_output`: when uagents/gRPC is loaded in the same process,
arduino-cli output picks up a timestamped "FD from fork parent" log line, so two compiles differ.
**Broken / known issues:**
- Pipeline runs now take a few seconds longer locally (arduino-cli); CI's python job has
  no arduino-cli, so there it stays `not_run` (warning) and the compile test skips.
**Next:** B: Builder output from the library; generated firmware.

## 2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/library-citations
**Changed:** `sht31.yaml` and `ssd1306_oled.yaml` cite datasheet pages for supply range,
accuracy, alternate I2C address, I2C clock and current (Sensirion SHT3x-DIS v7 Dec 2022;
Solomon Systech SSD1306 Rev 1.1 via the Adafruit mirror). New gotchas: SHT31 ADDR
(0x44/0x45, must not float); SSD1306 chip logic is 3.3V max (5V-safe only if the breakout
regulates/level-shifts).
**Broken / known issues:**
- Breakout-level logic voltage/regulators unverified (stated in `logic_voltage`).
- SSD1306 400 kHz I2C is derived from tcycle min 2.5 µs; only Rev 1.1 checked.
- Soil sensor and buzzer stay TODO (generic parts, no manufacturer document).
**Next:** pick specific breakout SKUs and cite their schematics; LCSC numbers.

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

## 2026-12-12 · KaskasR (with Claude Code) · kasra/questioner-llm
**Changed:** Questioner builds the Spec + assumptions with the ASI:One LLM
(`questioner/llm.py`, stdlib HTTP, `response_format` json_schema, strict). `core.py` stays
pure: `build_messages` (Reviewer feedback included on retries), `SPEC_SCHEMA`,
`parse_response` (source="LLM"). Bad replies are retried once, then `LLMError`.
No `ASI1_API_KEY` → fixture fallback, so tests/CI stay offline. `pipeline.py` now calls
`questioner.llm.run`. Root `conftest.py` blanks `ASI1_API_KEY` in every test (no paid calls).
Concierge runs the pipeline off the event loop and replies with a friendly error on failure.
**Broken / known issues:**
- Only the spec is real; Ideator/Builder still return the keyword-matched fixture, so an
  unrelated prompt gets a real spec with temp_oled parts.
- No multi-turn clarifying questions yet: unclear points land in `open_questions`
  (a Reviewer warning) instead of being asked.
- Endpoint verified with a fake key (clean 401); live call with a real key: see PR.
**Next:**
- A: multi-turn questions in the Concierge (ask open_questions, wait for the answer);
  Ideator picking from library/.
- B: library entries are now the bottleneck for a real Ideator.

## 2026-12-12 · KaskasR (with Claude Code) · kasra/concierge-live
**Changed:** Concierge verified live end to end: Agentverse "Chat with Agent" → mailbox →
`concierge-dev-kasra` on a laptop → full fixture package back in the chat. Added
`concierge.core.clean_prompt()`: ASI:One includes the `@agent1…` mention in the message
text, so leading `@mentions` are now stripped before running the pipeline.
**How to connect an agent (5 min):**
1. `uv run python -m <team>.agent` (needs `.env` with `DEV_NAME` + seed).
2. Open the "Agent inspector available at …" link from the log → **Connect** → **Mailbox**.
   The log should then say "Successfully registered as mailbox agent in Agentverse".
3. Restart the agent once (Ctrl+C, run again); the "Agent mailbox not found" warning is gone.
4. agentverse.ai → **Agents** → your agent → **Chat with Agent** (opens ASI:One pointed at it).
   This is the path we verified; finding the agent from ASI:One's "To:" box is untested.
**Harmless log noise:** "not enough funds to register on Almanac contract" (API registration
succeeds and is what the mailbox uses); occasional `Failed to retrieve messages: 503`
(Agentverse blip; the mailbox client retries).
**Broken / known issues:** Agent only reachable while the laptop runs it (needs the server).
Agent has no public handle/README on Agentverse yet, so ASI:One search won't find it.
**Next:**
- A: Questioner via ASI:One LLM (Task 2); set a handle + readme for the prod Concierge.
- B: register your agents with the steps above when you first run one.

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
