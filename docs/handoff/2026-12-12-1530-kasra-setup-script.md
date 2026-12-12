# One-command setup and "Run it yourself" README
2026-12-12 · KaskasR (with Claude Code) · kasra/setup-script

**Changed:** `scripts/setup.sh`: uv sync, creates a private `.env` (mode 600) with five
fresh seeds, `DEV_NAME` (asked, or from env/`$USER`), `CONCIERGE_MODE=agents`, optional
ASI:One key (asked, hidden); never overwrites an existing `.env`; installs Arduino libs if
arduino-cli exists; runs the pipeline once as a check. Tested from a fresh clone,
non-interactive. README: "Run it yourself" (setup → run_agents → Inspector/Mailbox → chat),
"Develop", and an up-to-date "Status". CLAUDE.md "How to run" points at the scripts.
**Broken / known issues:** the Inspector → Mailbox click is still manual (Agentverse UI).
**Next:** ask organizers how judges test; demo video.
