# Handoff log

Every PR adds an entry **at the top** (just below the template). Each session starts by
reading the last 5 entries. Keep entries short and concrete.

<!-- Template: copy below this line, newest entry goes directly under the template.

## YYYY-MM-DD · <name> · <branch>
**Changed:** what this PR did (files/folders).
**Broken / known issues:** what doesn't work yet, flaky tests, TODOs you added.
**Next:** the most useful next task, and who it's for.

-->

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
