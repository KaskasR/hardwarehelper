#!/usr/bin/env bash
# One-time (and re-runnable) setup of a fresh Ubuntu 24.04 server. Run as root:
#   ssh root@SERVER 'bash -s' < deploy/setup_server.sh
# Then copy the prod .env to /srv/hardwarehelper/src/.env and run deploy/update.sh.
set -euo pipefail

REPO="${REPO:-https://github.com/KaskasR/hardwarehelper.git}"
ARDUINO_CLI_VERSION="${ARDUINO_CLI_VERSION:-1.6.0}"
APP=/srv/hardwarehelper
AGENTS="questioner ideator builder reviewer concierge"

export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q git curl ca-certificates

# 2 GB swap: compiling Arduino sketches next to five Python agents can spike memory.
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  grep -q /swapfile /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# Unprivileged user that runs the agents.
id agent >/dev/null 2>&1 || useradd --system --create-home --home-dir "$APP" --shell /bin/bash agent

# Tools, pinned.
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh
command -v arduino-cli >/dev/null || curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/master/install.sh | BINDIR=/usr/local/bin sh -s "$ARDUINO_CLI_VERSION"

# Code.
if [ ! -d "$APP/src/.git" ]; then
  sudo -u agent git clone -q "$REPO" "$APP/src"
fi

# Services (started by update.sh once .env exists).
install -m 644 "$APP/src/deploy/hardwarehelper@.service" /etc/systemd/system/
systemctl daemon-reload
for a in $AGENTS; do systemctl enable -q "hardwarehelper@$a"; done

echo "Setup done. Next: copy .env to $APP/src/.env, then run deploy/update.sh as root."
