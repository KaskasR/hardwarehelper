# Handoff log

Every PR adds an entry **at the top** (just below the template). Each session starts by
reading the last 5 entries. Keep entries short and concrete.

<!-- Template: copy below this line, newest entry goes directly under the template.

## YYYY-MM-DD · <name> · <branch>
**Changed:** what this PR did (files/folders).
**Broken / known issues:** what doesn't work yet, flaky tests, TODOs you added.
**Next:** the most useful next task, and who it's for.

-->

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
