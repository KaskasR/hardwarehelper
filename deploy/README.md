# Deploy: all five agents on one always-on Linux server

Step-by-step version: [CHECKLIST.md](CHECKLIST.md).

All agents run on one server so the Concierge is always reachable from ASI:One and
the agent addresses never change. Each agent is its own process (own port, own seed).

## Why seeds live only on the server

An agent's address is derived from its seed. **Two processes with the same seed share
one address and steal each other's messages.** So:

- Prod seeds exist only in `/srv/circuit-agent/.env` on the server (mode `600`).
- Developers run dev agents with their own seeds and `AGENT_ENV=dev` + `DEV_NAME`,
  which also gives the agents different names (`concierge-dev-kasra`).
- Never run a prod seed on a laptop, not even "just to test".

## One-time server setup

```bash
# any Linux box with Docker (e.g. a small VPS)
sudo mkdir -p /srv/circuit-agent && sudo chmod 700 /srv/circuit-agent
sudo cp .env.example /srv/circuit-agent/.env   # then fill in prod values
sudo chmod 600 /srv/circuit-agent/.env
git clone https://github.com/KaskasR/hardwarehelper.git /srv/circuit-agent/src
cd /srv/circuit-agent/src
docker build -f deploy/Dockerfile -t circuit-agent .
```

In the prod `.env`:

- `AGENT_ENV=prod`.
- A long random `<TEAM>_SEED` for each agent
  (`python -c "import secrets; print(secrets.token_hex(32))"`).
- `CONCIERGE_MODE=agents`. The default is `local`, which runs every stage inside the
  Concierge and leaves the four team containers idle.
- `CONCIERGE_SEED` (or `CONCIERGE_ADDRESS`) must be visible to every agent. Team agents
  accept Tasks only from the Concierge's address (`builder/allowlist.py`); with
  `AGENT_ENV=prod` and neither variable set, they ignore all Tasks. Sharing one `.env`
  across the five containers, as below, covers this.
- `<TEAM>_ADDRESS` values are optional: each address is derived from that agent's
  `<TEAM>_SEED` when all agents share this `.env`. Set them only if an agent runs
  elsewhere.

## Run all five

```bash
for agent in concierge questioner ideator builder reviewer; do
  docker rm -f "ca-$agent" 2>/dev/null
  docker run -d --name "ca-$agent" --restart unless-stopped --network host \
    --env-file /srv/circuit-agent/.env \
    circuit-agent uv run --no-sync python -m "$agent.agent"
done
docker ps --filter name=ca-
docker logs -f ca-concierge
```

`--network host` keeps the default ports 8001-8005 (override with `<TEAM>_PORT`). It also
means the team agents' ports 8002-8005 are reachable from outside the server, so firewall
them (only the server itself needs to reach them).

## Register on Agentverse / connect to ASI:One

1. `docker logs ca-concierge` and open the **Agent Inspector** link it prints.
2. Click **Connect** and choose **Mailbox**. Only the Concierge uses a mailbox by default
   (ASI:One must reach it); the team agents listen on local endpoints
   (`http://AGENT_HOST:<port>/submit`, see `shared/config.py`). Repeat for a team agent
   only if `AGENT_MAILBOX` or `<TEAM>_MAILBOX` is true.
3. In Agentverse, confirm the Concierge shows the Agent Chat Protocol in its manifest
   (we include it with `publish_manifest=True`).
4. Put each agent's address and Agentverse link in the root README table.

## Updating

```bash
cd /srv/circuit-agent/src && git pull && docker build -f deploy/Dockerfile -t circuit-agent .
# then re-run the "Run all five" loop
```

TODO: a GitHub Action that redeploys on merge to `main` (SSH to the server, pull,
rebuild, restart the five containers). Not built yet. It will need a deploy key
and the server host stored as repository secrets, never in the repo.

## Not verified yet

The Dockerfile has not been built locally (no Docker on the dev machine when this
was written). Build it once on the server and fix anything that breaks.
