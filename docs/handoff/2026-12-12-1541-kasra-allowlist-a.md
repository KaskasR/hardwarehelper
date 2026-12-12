# Questioner and Ideator agents accept Tasks only from the Concierge
2026-12-12 · KaskasR (with Claude Code) · kasra/allowlist-a (on top of #35)

**Changed:** `questioner/agent.py` and `ideator/agent.py` use Andrew's
`builder/allowlist.py` policy exactly like the Builder/Reviewer agents: strangers are
ignored with a warning; the policy is logged at startup. Tests call the real handlers.
`.env.example`: `CONCIERGE_ADDRESS=` (optional; derived from CONCIERGE_SEED otherwise).
**Note:** the policy lives in builder/ (Owner B); it could move to shared/ later since all
four team agents use it.
