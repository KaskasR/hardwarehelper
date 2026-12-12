# Deploy checklist: all five agents on one Linux server

Step by step, copy-pasteable. Background and the reasons behind each step are in
[README.md](README.md). Paths assume `/srv/circuit-agent` as in that file.

## 1. Prerequisites

- [ ] An always-on Linux box (a small VPS is enough) with `git` and Docker (`docker run hello-world` works).
- [ ] Ports 8001-8005 free on it (defaults in `shared/config.py`; the client in step 6 uses 8090).
- [ ] From the team (user / Kasra), before starting:
  - [ ] server access (SSH);
  - [ ] **prod seeds**, generated on the server in step 2 and never copied to a laptop;
  - [ ] `ASI1_API_KEY` (ASI:One LLM; without it the Questioner/Ideator fall back to fixture data, `questioner/llm.py`, `shared/llm.py`);
  - [ ] optional `LCSC_API_KEY` + `LCSC_API_SECRET` (`builder/lcsc.py`).
- [ ] An Agentverse account (agentverse.ai) for the Mailbox step.

## 2. Server `.env`

```bash
sudo mkdir -p /srv/circuit-agent && sudo chmod 700 /srv/circuit-agent
sudo git clone https://github.com/KaskasR/hardwarehelper.git /srv/circuit-agent/src
sudo cp /srv/circuit-agent/src/.env.example /srv/circuit-agent/.env
sudo chmod 600 /srv/circuit-agent/.env
# one seed per agent; run five times and paste each into .env
python3 -c "import secrets; print(secrets.token_hex(32))"
sudo nano /srv/circuit-agent/.env
```

| Variable | Required? | Prod value | Read in |
|---|---|---|---|
| `AGENT_ENV` | yes | `prod` (plain agent names, allowlist fails closed) | `shared/config.py` |
| `DEV_NAME` | no (dev only) | leave blank | `shared/config.py` |
| `CONCIERGE_SEED`, `QUESTIONER_SEED`, `IDEATOR_SEED`, `BUILDER_SEED`, `REVIEWER_SEED` | yes | a different 64-hex-char secret each | `shared/config.py` |
| `CONCIERGE_ADDRESS` | no if `CONCIERGE_SEED` is in the same `.env` | team agents accept Tasks only from this address (#35), derived from `CONCIERGE_SEED` when blank | `builder/allowlist.py` |
| `QUESTIONER_ADDRESS`, `IDEATOR_ADDRESS`, `BUILDER_ADDRESS`, `REVIEWER_ADDRESS` | no | blank (derived from the seeds); set only if an agent runs on another machine. Copy them from the logs after the first start for the README table | `shared/config.py`, `concierge/remote.py` |
| `CONCIERGE_MODE` | recommended | `agents` (Concierge messages the four team agents); blank = `local`, everything in the Concierge process | `concierge/agent.py` |
| `AGENT_MAILBOX` | no | blank: only the Concierge uses a mailbox, team agents use local endpoints | `shared/config.py` |
| `<TEAM>_MAILBOX` | no | blank; `true` gives that one agent a mailbox | `shared/config.py` |
| `AGENT_HOST` | no | blank (`127.0.0.1`, fine with `--network host`) | `shared/config.py` |
| `CONCIERGE_PORT` ... `REVIEWER_PORT` | no | blank = 8001-8005 | `shared/config.py` |
| `ASI1_API_KEY` | strongly recommended | the team's key | `questioner/llm.py`, `shared/llm.py` |
| `ASI1_MODEL` | no | blank = `asi1-mini` | `questioner/llm.py`, `shared/llm.py` |
| `LCSC_API_KEY`, `LCSC_API_SECRET` | no | both or neither. Without them, prices and stock show `?` (`concierge/core.py`) | `builder/lcsc.py` |
| `GITHUB_GIST_TOKEN` | no | unused for now | (nothing reads it) |

- [ ] `AGENT_ENV=prod`, five distinct seeds, `CONCIERGE_MODE=agents`, `ASI1_API_KEY` set.
- [ ] `ls -l /srv/circuit-agent/.env` shows `-rw-------`.
- [ ] Never commit this file. **Never run a prod seed on a laptop**: two processes with one
      seed share an address and steal each other's messages.

## 3. Build the image

```bash
cd /srv/circuit-agent/src
docker build -f deploy/Dockerfile -t circuit-agent .
# arduino-cli + AVR core + pinned libs (fixtures/arduino-libs.txt) are in the image:
docker run --rm circuit-agent arduino-cli lib list
docker run --rm circuit-agent ./scripts/compile_fixtures.sh   # compiles fixtures/*/sketch from /app
```

- [ ] Build succeeds (first build downloads the AVR core, a few minutes).
- [ ] `lib list` shows every library in `fixtures/arduino-libs.txt`.
- [ ] `compile_fixtures.sh` exits 0 with no `FAILED:` lines.

## 4. Run all five

Same loop as [README.md](README.md). Team agents first, so they are up when the Concierge starts calling them.

```bash
for agent in questioner ideator builder reviewer concierge; do
  docker rm -f "ca-$agent" 2>/dev/null
  docker run -d --name "ca-$agent" --restart unless-stopped --network host \
    --env-file /srv/circuit-agent/.env \
    circuit-agent uv run --no-sync python -m "$agent.agent"
  sleep 2
done
docker ps --filter name=ca-
for a in questioner ideator builder reviewer concierge; do echo "== $a"; docker logs "ca-$a" 2>&1 | tail -n 8; done
```

- [ ] `docker ps` lists five `ca-*` containers, all `Up` (not `Restarting`).
- [ ] Every log has `Starting agent with address: agent1q...`.
- [ ] Each team agent log has `accepting tasks only from the Concierge (agent1q...)`, and that
      address equals the Concierge's (`builder/allowlist.py`).
- [ ] Concierge log has `mode: agents (...)` (not `mode: local` or `mode: agents requested but team addresses unknown`).
- [ ] Concierge log has `Agent inspector available at ...`.
- [ ] No `Traceback` / `ConfigError` (e.g. `BUILDER_SEED is not set`).

## 5. Agentverse / ASI:One

- [ ] `docker logs ca-concierge 2>&1 | grep -i inspector`, open the link, click **Connect**, then **Mailbox**.
- [ ] Log then says `Successfully registered as mailbox agent in Agentverse`.
- [ ] Restart once (`docker restart ca-concierge`); the `Agent mailbox not found` warning is gone.
- [ ] Team agents need no Mailbox by default (local endpoints). Only if you set
      `AGENT_MAILBOX=true` / `<TEAM>_MAILBOX=true`: repeat the two steps above for each one.
- [ ] agentverse.ai, **Agents**, `concierge`: the manifest lists the Agent Chat Protocol
      (`publish_manifest=True` in `concierge/agent.py`).
- [ ] Paste the profile (name, handle, README) from `deploy/agentverse-profile.md`
      (in PR #44, branch `andrewwang/agentverse-profile`, if not on `main` yet).
- [ ] Put each agent's address and Agentverse link in the root `README.md` table.

## 6. Smoke test

From the server (fresh client identity each run, port 8090; Concierge address from `CONCIERGE_SEED` in the env file):

```bash
docker run --rm --network host --env-file /srv/circuit-agent/.env circuit-agent \
  uv run --no-sync python scripts/chat_client.py "temperature display with an OLED"
# multi-turn (answer the clarifying questions): add more args, e.g. ... "an alarm" "skip"
```

- [ ] It prints `>>> <your message>`, the reply, then `--- reply in N s` and exits 0.
      `(no reply within 300 s)` and exit 1 means no reply (see section 7).
- [ ] The reply is either clarifying questions (shown as `[card: ...]` lines), or the package:
      `# Circuit design: ...`, `## Parts list` (LCSC numbers, price/stock or `?`),
      `## Wiring` (Uno pin table), `## Firmware` (sketch + compile status), `## Feature ideas`.
- [ ] `docker logs ca-concierge` shows `chat from ...` and `replied to ... (done)`.
- [ ] ASI:One: agentverse.ai, **Agents**, `concierge`, **Chat with Agent**, send the same prompt,
      and the same package comes back.

## 7. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Team agent logs `prod mode, ignoring ALL tasks` or `ignored task from ...: not the Concierge`; chat never finishes | Allowlist (#35): set `CONCIERGE_SEED` (or `CONCIERGE_ADDRESS`) in the same `.env`, matching the running Concierge; re-run the loop |
| `address already in use` | Something already holds 8001-8005 (or 8090): an old `ca-*` container, a `./scripts/run_agents.sh`, or another service. `docker ps`, `ss -ltnp \| grep 800`; stop it or set `<TEAM>_PORT` |
| `Failed to retrieve messages: 503` now and then | Agentverse blip; the mailbox client retries. Ignore unless constant |
| `not enough funds to register on Almanac contract` | Harmless: the API registration succeeds and the mailbox uses it |
| Replies go missing / arrive elsewhere | The same seed is running twice (laptop + server, or two containers). Stop the duplicate; if a prod seed leaked, generate a new one and re-register |
| `mode: agents requested but team addresses unknown` | A team seed/address is blank in `.env` |
| Prices all `?` | No `LCSC_API_KEY`/`LCSC_API_SECRET` (expected) or the LCSC API is failing |

## 8. Updating

```bash
cd /srv/circuit-agent/src && sudo git pull
docker build -f deploy/Dockerfile -t circuit-agent .
# then re-run the loop from section 4 (it removes and recreates each container)
```

- [ ] After the update, re-check section 4 log lines and run the section 6 smoke test.
