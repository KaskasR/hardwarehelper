# Concierge asks follow-up questions
2026-12-12 · KaskasR (with Claude Code) · kasra/followup-questions

**Changed:**
- `concierge/chat.py` (new): one chat turn. Runs only the questioner stage first; if the
  spec has `open_questions`, replies with them and remembers the conversation; the next
  message is the answers (re-run with request + answers) or "skip"-like (finish with the
  first spec). Asks at most once. "start over" or 30 min idle forgets the conversation.
- `concierge/core.py`: pure helpers (`Conversation`, `format_questions`, `merge_answers`,
  skip/reset detection); package title is the first line of the prompt.
- `concierge/agent.py`: stores the open conversation in `ctx.storage` per sender address.
- `pipeline.py` (co-owned): `run(..., stop_after=)` and `resume(state, start_at=)`.
- `questioner/core.py` prompt: ask 1-3 questions only when the core purpose is vague; use
  defaults for details; never ask again once answers are included.
**Verified live (ASI:One LLM):** "an alarm" → 3 questions → answer → door-alarm spec.
"temperature display with an OLED" / "plant moisture alarm" → no questions, straight design.
**Broken / known issues:**
- "something for my desk" still gets an invented purpose sometimes (LLM variance).
- Parts/wiring/firmware still fixture-based (keyword match), so the door alarm gets
  temp_oled parts until the Ideator/Builder are real.
- Conversations live in the agent's local storage file; fine for one server.
**Next:** A: Ideator (in progress in a parallel worktree, `kasra/ideator`).
