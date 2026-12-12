# Builder/Reviewer agents always reply, even when they fail; end-to-end check in agents mode
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/e2e-agent-fixes · PR #<n>

**Changed:**
- `builder/agent.py`: new `handle_task_safely()`. If anything fails (bad payload, or
  `core.run` raising, e.g. `FirmwareError` when the Uno runs out of pins), it logs the
  exception and replies with an empty Result. Before this, the handler crashed without
  replying, so the Concierge waited out its 240 s timeout and told the user "the builder
  agent didn't respond". Now the Reviewer rejects the empty build at once.
- `reviewer/agent.py`: new `review_safely()`. A review that raises now fails closed with
  a `review_failed` error owned by the reviewer, instead of not replying.
- Tests for both in `builder/tests/test_agent.py` and `reviewer/tests/test_agent.py`.
  They use a private event loop, not `asyncio.run()`, so later `Agent()` builds still work.

**End-to-end check (agents mode, no ASI key):**
- All five agents ran locally with `AGENT_MAILBOX=` (blank),
  `CONCIERGE_MAILBOX=false` and `CONCIERGE_MODE=agents`.
- About ten chat_client prompts each returned a package in 4-7 s, all with compile `ok`
  and Reviewer warnings only.

**Broken / known issues (not fixed here):**
- Without a key, every prompt gets one of two fixtures, chosen by keyword (owner A,
  `concierge/core.py` `pick_fixture`). So no question card, and no "not covered" message.
- Any message after a finished design starts a new project titled with that text, e.g.
  "Circuit design: skip" (owner A).
- `scripts/run_agents.sh` ignores SIGTERM because the trap waits for the foreground
  `tail | grep`.
- `AGENT_MAILBOX=true` in a local `.env` puts all five agents on mailboxes.
- When an agent ignores a stranger's Task, uagents logs "ERROR No valid reply". This is
  only noise.

**Next:**
- A: a shared deadline in `AgentRunner`; check `project_id` and `team` on replies; a
  per-sender lock.
- Co-owned: background the watcher in `run_agents.sh`.
