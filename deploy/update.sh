#!/usr/bin/env bash
# Pull the latest main, install deps, restart all agents. Run as root on the server:
#   ssh root@SERVER /srv/hardwarehelper/src/deploy/update.sh
set -euo pipefail
APP=/srv/hardwarehelper
AGENTS="questioner ideator builder reviewer concierge"

if [ ! -f "$APP/src/.env" ]; then
  echo "Missing $APP/src/.env (copy the prod .env first)"; exit 1
fi
chown agent:agent "$APP/src/.env" && chmod 600 "$APP/src/.env"

sudo -u agent -H bash -c "cd $APP/src && git pull -q --ff-only && uv sync -q --locked --no-dev && ./scripts/arduino_setup.sh >/dev/null"
install -m 644 "$APP/src/deploy/hardwarehelper@.service" /etc/systemd/system/
systemctl daemon-reload

# Team agents first, then the Concierge.
for a in $AGENTS; do systemctl restart "hardwarehelper@$a"; sleep 2; done
sleep 5
systemctl --no-pager --lines=0 status $(for a in $AGENTS; do echo "hardwarehelper@$a"; done) | grep -E "●|Active:"
echo "Logs: journalctl -u 'hardwarehelper@*' -f"
