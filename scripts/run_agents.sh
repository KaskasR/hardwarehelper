#!/usr/bin/env bash
# Start all five agents on this machine. Logs go to logs/<agent>.log; Ctrl+C stops all.
#   ./scripts/run_agents.sh            # all five
#   ./scripts/run_agents.sh builder    # just some
# Team agents listen on local endpoints (127.0.0.1:8002-8005). Only the Concierge uses an
# Agentverse mailbox. Set CONCIERGE_MODE=agents in .env so it calls them over messages.
set -euo pipefail
cd "$(dirname "$0")/.."

agents=("$@")
if (( ${#agents[@]} == 0 )); then
  # Team agents first, so they're registered before the Concierge starts calling them.
  agents=(questioner ideator builder reviewer concierge)
fi

mkdir -p logs
pids=()
cleanup() { kill "${pids[@]}" 2>/dev/null || true; wait 2>/dev/null || true; }
trap cleanup EXIT INT TERM

for agent in "${agents[@]}"; do
  uv run --no-sync python -m "$agent.agent" >"logs/$agent.log" 2>&1 &
  pids+=($!)
  echo "started $agent (pid $!) -> logs/$agent.log"
  sleep 2
done

echo "All started. Watching for errors (Ctrl+C to stop all)..."
tail -n 0 -F logs/*.log | grep --line-buffered -E "ERROR|Traceback|mode:|chat from|replied to"
