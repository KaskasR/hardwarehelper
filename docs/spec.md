# Project spec: Circuit Design Agent

The single source of truth for *what* we build. `CLAUDE.md` covers *how* we work and
`docs/decisions.md` records *why*.

## One-liner

Describe a device in plain words on ASI:One and get back a buildable Arduino Uno design:
parts list with LCSC part numbers and prices, a wiring table, firmware that compiles, and
ideas for what to add next.

## Who it's for

Beginners and hobbyists who know what they want a gadget to do but not which parts to buy,
how to wire them, or how to write the firmware.

## User flow

1. The user messages the **Concierge** on ASI:One / Agentverse, e.g. *"plant moisture alarm
   with a buzzer"*.
2. If the request is vague (*"an alarm"*), the Concierge replies with 1-3 follow-up
   questions as an **interactive card** (dropdowns of likely answers, "Anything else?",
   Skip / Design it). It asks at most once. Clear requests skip this step.
3. The Concierge runs the teams in order, with the Reviewer checking every handoff:
   Questioner → Ideator → Builder.
4. The user gets one reply: spec and assumptions, parts list (prototype breakouts + PCB
   chips with LCSC numbers, price and stock where known), why each part was chosen,
   anything the parts library can't cover yet, the wiring table, notes before uploading,
   the Arduino sketch (with compile status and pinned libraries), feature ideas, and the
   Reviewer's notes.

## Agents and responsibilities

| Agent | Input → output | How |
|---|---|---|
| Concierge | chat message → package | Agent Chat Protocol, mailbox, interactive cards; per-sender conversation state; calls the four teams by `Task`/`Result` messages (`CONCIERGE_MODE=agents`) |
| Questioner | prompt (+ answers) → `Spec`, assumptions, open questions with options, alarm threshold | ASI:One LLM, strict JSON schema; never invents part types or levels |
| Ideator | spec → part choices (with reasons and alternatives), feature ideas, uncovered items | ASI:One LLM restricted to the curated parts library (I2C address clashes are checked by the Reviewer, `reviewer/checks.py`) |
| Builder | parts → BOM, datasheet facts, wiring, firmware, quote | Library + Uno board file → BOM/wiring; generated sketch compiled with arduino-cli; LCSC Open API for price/stock |
| Reviewer | state after each stage → issues | Plain code, 16 checks: pins used twice, I2C clashes, pin capability, power/ground per module, sketch vs wiring, pinned libraries, missing LCSC data, uncovered items. Errors go back to the owning team (max 2 retries) |

## Rules the product follows

- **Arduino Uno only** (5V logic). One board keeps wiring and compile rules checkable.
- **Curated parts library only**: every module has a pinout, Arduino library + version,
  I2C addresses and gotchas with sources. Anything else is reported as *not covered*
  rather than guessed.
- **Never invent real-world data**: unknown LCSC numbers stay `C_TODO`, unknown prices and
  datasheet values stay empty, and unstated alarm levels are never made up (the firmware
  gets a calibration step instead).
- **Graceful degradation**: without an ASI:One key the agents use built-in demo data;
  without arduino-cli the firmware is generated but not compiled; without LCSC keys prices
  stay empty. Each case is labeled in the reply.

## Fetch.ai requirements → where they're met

| Requirement | Where |
|---|---|
| Agents built with uAgents | `*/agent.py` (5 agents) |
| Registered on Agentverse | every agent registers on start; Concierge connected via mailbox (README table) |
| Agent Chat Protocol, usable from ASI:One | `concierge/agent.py` (`chat_protocol_spec`, `publish_manifest=True`) |
| No custom frontend | the only UI is ASI:One / Agentverse chat (+ interactive cards) |
| Public repo with run/test instructions | README "Run it yourself", `scripts/setup.sh`, CI |

## Demo prompts

| Prompt | Shows |
|---|---|
| *temperature display with an OLED* | two I2C parts on one bus, Adafruit libraries, compiled sketch |
| *humidity monitor that beeps above 70%* | the user's level becomes the firmware threshold (needs `ASI1_API_KEY`; without it the Questioner uses demo data and the sketch starts in calibration mode) |
| *an alarm* | follow-up questions as an interactive card |
| *night light that turns on when it's dark* | photoresistor + LED from the library |
| *a robot car* | honest "not covered by the parts library yet" |

## Out of scope (this week)

Boards other than the Uno, custom PCB layout, parts outside the curated library,
multi-turn design editing after the package is delivered.
