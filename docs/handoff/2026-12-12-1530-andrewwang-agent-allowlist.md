# Builder and Reviewer agents accept Tasks only from the Concierge
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/agent-allowlist

**Changed:**
- Owner B agrees to the sender allowlist asked for in
  `2026-12-12-1503-kasra-concierge-remote.md`; this PR adds it.
- `builder/allowlist.py` (new, pure): `sender_policy()` takes the Concierge's address from
  `shared.config.agent_address("concierge")`: `CONCIERGE_ADDRESS` if set, otherwise
  derived from `CONCIERGE_SEED` (works whenever all five agents share one `.env`, as on
  the laptop and the server).
- `builder/agent.py`, `reviewer/agent.py`: a Task from any other sender is **ignored**
  (no reply, so a stranger can't use us) with a warning log line
  `ignored task from <addr>: not the Concierge`. At startup each agent logs its policy.
  The Builder handler order is unchanged after the check (core.run → compile → LCSC → send).
- **Concierge address unknown** (neither variable set): `AGENT_ENV=dev` accepts every
  sender and logs a startup warning; `AGENT_ENV=prod` ignores every Task (fail closed)
  and logs a startup error.
- Tests: `builder/tests/test_allowlist.py` (policy + calling the real handlers with a fake
  context, no network).

**Broken / known issues:**
- `.env.example` (root, co-owned) has no `CONCIERGE_ADDRESS=` line. Suggest adding it
  under "Team agent addresses" with: "Builder/Reviewer accept Tasks only from this
  address; optional, derived from CONCIERGE_SEED". Not changed here.
- Questioner and Ideator agents (Owner A) have no allowlist yet; they can import
  `builder.allowlist.sender_policy`, or the helper can move to `shared/` in its own PR.

**Next:** A: same check in questioner/ideator agents. Deploy: make sure the server's
`.env` has `CONCIERGE_SEED` (or `CONCIERGE_ADDRESS`) for the team agents.
