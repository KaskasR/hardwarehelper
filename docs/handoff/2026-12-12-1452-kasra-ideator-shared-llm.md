# Ideator uses shared/llm.py and fills ideator.uncovered
2026-12-12 · KaskasR (with Claude Code) · kasra/ideator-shared-llm · PR #TBD

**Changed:** `ideator/llm.py` now uses `shared.llm` (`settings`, `chat_json`, `ask_json`);
the copied HTTP helper and the hand-written retry loop are gone. `ideator/core.py`:
`parse_response` returns `uncovered` (spec items no library module provides, plus roles
the LLM marked unsuitable, deduped) as its own field. The fake "Not covered by the parts
library yet" feature idea and `retry_messages` are removed. The Concierge shows the
field since #19. Verified live: "temperature display with an OLED that also moves a servo …"
→ SHT31 + SSD1306, "servo motor" under "Not covered by the parts library yet".
**Broken / known issues:** Builder firmware is still the fixture, so sketch pins can
disagree with the generated wiring (Reviewer warning).
**Next:**
- Questioner: switch to `shared.llm.ask_json` (gets the error-feedback retry) and drop its
  own copy of `chat_json` (A, when no other session is in `questioner/`).
- B, optional: Reviewer warning when `ideator.uncovered` is non-empty.
