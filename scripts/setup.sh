#!/usr/bin/env bash
# One-command local setup: dependencies, a private .env with fresh seeds, Arduino libraries.
#   ./scripts/setup.sh            # interactive (asks for a name and an optional API key)
#   DEV_NAME=judge ./scripts/setup.sh </dev/null   # non-interactive
# Safe to re-run: an existing .env is never overwritten.
set -euo pipefail
cd "$(dirname "$0")/.."

say() { printf '\n==> %s\n' "$*"; }

if ! command -v uv >/dev/null; then
  echo "uv is required: https://docs.astral.sh/uv/getting-started/installation/"
  echo "  macOS:  brew install uv     Linux:  curl -LsSf https://astral.sh/uv/install.sh | sh"
  exit 1
fi

say "Installing Python dependencies (uv installs Python 3.12 if needed)"
uv sync -q

if [ -f .env ]; then
  say ".env already exists; leaving it as is"
else
  say "Creating .env with fresh random seeds"
  name="${DEV_NAME:-}"
  key="${ASI1_API_KEY:-}"
  if [ -z "$name" ] && [ -t 0 ]; then
    read -r -p "Your name, used in agent names like concierge-dev-<name> [${USER:-dev}]: " name
  fi
  name="$(printf '%s' "${name:-${USER:-dev}}" | tr -cd 'A-Za-z0-9_-')"
  if [ -z "$key" ] && [ -t 0 ]; then
    read -r -s -p "ASI:One API key (Enter to skip; without it agents use demo data): " key
    echo
  fi
  DEV_NAME="$name" KEY="$key" uv run --no-sync python - <<'PY'
import os, re, secrets, pathlib
text = pathlib.Path(".env.example").read_text()
def put(var, value):
    global text
    text = re.sub(rf"^{var}=.*$", f"{var}={value}", text, flags=re.M)
put("AGENT_ENV", "dev")
put("DEV_NAME", os.environ["DEV_NAME"])
put("CONCIERGE_MODE", "agents")
for agent in ("CONCIERGE", "QUESTIONER", "IDEATOR", "BUILDER", "REVIEWER"):
    put(f"{agent}_SEED", secrets.token_hex(32))
if os.environ.get("KEY"):
    put("ASI1_API_KEY", os.environ["KEY"])
p = pathlib.Path(".env")
p.write_text(text)
p.chmod(0o600)
PY
  echo "Wrote .env (private, git-ignored). Your agents are named *-dev-$name."
fi

if command -v arduino-cli >/dev/null; then
  say "Installing the Arduino AVR core and pinned libraries"
  ./scripts/arduino_setup.sh >/dev/null
else
  say "arduino-cli not found: designs still work, but firmware won't be compiled"
  echo "  Install: https://arduino.github.io/arduino-cli/latest/installation/ (macOS: brew install arduino-cli)"
fi

say "Checking everything works"
uv run --no-sync python -m pipeline "temperature display with an OLED" >/dev/null && echo "pipeline: ok"

cat <<'MSG'

Done. Next:
  1. ./scripts/run_agents.sh            start all five agents (keep this window open)
  2. Open the "Agent inspector available at ..." link from logs/concierge.log,
     click Connect -> Mailbox, then restart (Ctrl+C, run step 1 again)
  3. agentverse.ai -> Agents -> concierge-dev-<name> -> Chat with Agent
     and send: temperature display with an OLED
MSG
