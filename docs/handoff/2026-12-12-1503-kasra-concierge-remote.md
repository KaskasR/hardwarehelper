# Concierge calls the team agents over messages
2026-12-12 · KaskasR (with Claude Code) · kasra/concierge-remote

**Changed:**
- `concierge/remote.py`: `LocalRunner` (in-process, as before) and `AgentRunner` (each stage
  is a `Task` via `ctx.send_and_receive` to that team's agent; reviews go to the Reviewer
  agent; retry rule from `pipeline.resume_async`). Timeouts: 90 s LLM stages, 240 s Builder,
  30 s Reviewer. A silent agent → "Sorry, the builder agent didn't respond (...)".
- `concierge/chat.py` is async and takes a runner; `agent.py` picks it from
  `CONCIERGE_MODE=local|agents` (agents falls back to local if an address is unknown).
- `scripts/run_agents.sh`: starts all five, logs in `logs/<agent>.log`, Ctrl+C stops all.
- `.env.example`: `CONCIERGE_MODE`, `AGENT_MAILBOX`/`AGENT_HOST` docs; addresses optional.
**How to run it:** in `.env` set `CONCIERGE_MODE=agents` and make sure `AGENT_MAILBOX` is
blank (an old `AGENT_MAILBOX=true` forces every agent onto a mailbox). Then
`./scripts/run_agents.sh`. Team agents need no Inspector step (local endpoints); the
Concierge keeps its mailbox.
**Verified live:** Agentverse chat → Concierge → Questioner → Reviewer → Ideator → Reviewer →
Builder (compiles) → Reviewer → reply, all as real agent messages on one laptop.
**Broken / known issues:**
- Team agents accept Tasks from anyone who knows their address (spends ASI:One credit).
  Needs a sender allowlist (only the Concierge); touches builder/ and reviewer/ agents,
  so it's for Owner B to agree to.
- The chat handler is busy for the whole design (~tens of seconds); other users queue.
**Next:** deploy all five on the server (deploy/README.md), same .env pattern.
