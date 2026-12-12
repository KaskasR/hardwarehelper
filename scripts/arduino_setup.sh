#!/usr/bin/env bash
# Install the Arduino AVR core and every library pinned in fixtures/arduino-libs.txt.
# Used by CI, deploy/Dockerfile and local setup. Requires arduino-cli on PATH.
set -euo pipefail
cd "$(dirname "$0")/.."

AVR_CORE="${AVR_CORE:-arduino:avr@1.8.8}"

arduino-cli core update-index
arduino-cli core install "$AVR_CORE"

libs=()
while IFS= read -r line; do
  line="${line%%#*}"; line="$(echo "$line" | xargs)"
  [[ -n "$line" ]] && libs+=("$line")
done < fixtures/arduino-libs.txt

if (( ${#libs[@]} )); then
  arduino-cli lib install "${libs[@]}"
fi
arduino-cli lib list
