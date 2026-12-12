# Deploy checklist
2026-12-12 · andrewwang · andrewwang/deploy-checklist · PR #TBD

**Changed:** new `deploy/CHECKLIST.md`: copy-pasteable server deploy (prereqs, prod `.env`
table of every variable the code reads, build + in-image compile check, run loop with the
log lines that mean success, Agentverse Mailbox + profile, `scripts/chat_client.py` smoke
test run inside the image, troubleshooting, updating). One link line added to
`deploy/README.md`. `deploy/` is co-owned.
**Broken / known issues:** not run on a real server yet (no agents started: a test was using
the dev seeds). The Docker build and `docker run ... ./scripts/compile_fixtures.sh` are
still unverified. Team agents need no Mailbox by default (`shared/config.py`), so the README's
"Repeat for every agent" only applies with `AGENT_MAILBOX=true`.
**Next:** whoever gets the server: follow the checklist top to bottom and fix anything
that's wrong in it; then fill in the README address table.
