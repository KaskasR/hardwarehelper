# Deploy: all five agents on one always-on Linux server

All agents run on one Ubuntu 24.04 server as **systemd services** (one per agent, restarted
automatically on crash or reboot). The Concierge uses an Agentverse mailbox so ASI:One can
reach it; the four team agents listen on `127.0.0.1:8002-8005`, so nothing but SSH needs
to be open to the internet. The Concierge runs with `CONCIERGE_MODE=agents`.

Files: `setup_server.sh` (one-time), `update.sh` (every deploy),
`hardwarehelper@.service` (systemd unit template). `Dockerfile` is an older, untested
alternative; the systemd path is the supported one.

## Why seeds live only on the server

An agent's address is derived from its seed. **Two processes with the same seed share
one address and steal each other's messages.** So prod uses its own seeds
(`AGENT_ENV=prod`, plain agent names like `concierge`), stored only in
`/srv/hardwarehelper/src/.env` on the server (owner `agent`, mode `600`). Never run the
prod seeds on a laptop. Laptops use `AGENT_ENV=dev` + `DEV_NAME` + their own seeds.

## First deploy

Needs: a server (2 GB RAM recommended) with your SSH key, and its IP as `$SERVER`.

```bash
# 1. Install tools, user, swap, code, services (safe to re-run)
ssh root@$SERVER 'bash -s' < deploy/setup_server.sh

# 2. Make a prod .env locally (new seeds), copy it up, delete the local copy
cp .env.example /tmp/prod.env   # then edit /tmp/prod.env:
#    AGENT_ENV=prod, CONCIERGE_MODE=agents, five new *_SEED values
#    (python -c "import secrets; print(secrets.token_hex(32))"), ASI1_API_KEY (a prod key)
scp /tmp/prod.env root@$SERVER:/srv/hardwarehelper/src/.env && rm /tmp/prod.env

# 3. Install deps, start everything
ssh root@$SERVER /srv/hardwarehelper/src/deploy/update.sh
```

## Connect the Concierge to Agentverse (once)

The prod Concierge has a new address, so it needs its own mailbox:

1. Open an SSH tunnel so the Inspector can see it:
   `ssh -L 8001:127.0.0.1:8001 root@$SERVER`
2. Find the Inspector link: `journalctl -u hardwarehelper@concierge | grep inspector`
3. Open it in your browser → **Connect** → **Mailbox**.
4. Restart it: `systemctl restart hardwarehelper@concierge`.
5. Put the address and Agentverse link in the root README's agent table.

## Day to day

```bash
ssh root@$SERVER /srv/hardwarehelper/src/deploy/update.sh      # deploy latest main
ssh root@$SERVER "journalctl -u 'hardwarehelper@*' -f"         # live logs, all agents
ssh root@$SERVER systemctl status 'hardwarehelper@*'           # are they up?
ssh root@$SERVER systemctl restart hardwarehelper@builder      # restart one
```

TODO: a GitHub Action that runs `update.sh` over SSH on merge to `main`. It needs a deploy
key and the server host as repository secrets, never in the repo.
