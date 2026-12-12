#!/usr/bin/env bash
# Compile every fixture sketch for the Arduino Uno. Exit non-zero if any fails.
set -euo pipefail
cd "$(dirname "$0")/.."

FQBN="${FQBN:-arduino:avr:uno}"
status=0
for sketch in fixtures/*/sketch; do
  echo "::group::compile $sketch"
  if ! arduino-cli compile --fqbn "$FQBN" --warnings default "$sketch"; then
    echo "FAILED: $sketch"; status=1
  fi
  echo "::endgroup::"
done
exit $status
