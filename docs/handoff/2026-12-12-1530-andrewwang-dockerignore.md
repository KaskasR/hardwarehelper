# .dockerignore: keep .env, seeds and the host venv out of the image
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/dockerignore

**Changed (co-owned root file, for Kasra):** new `.dockerignore`. `deploy/Dockerfile`
ends with `COPY . .`, and the repo had no `.dockerignore`, so building from a working
copy would (1) bake `.env` (seeds, API keys) into the image, and (2) copy the host's
`.venv` over the image's `/app/.venv` (`UV_PROJECT_ENVIRONMENT`), so on a Mac
`uv run --no-sync` would run macOS binaries inside Linux and fail. Also skips `.git`,
`.claude/` worktrees, logs, caches and uAgents local state files.

**Broken / known issues:** the image itself was **not built**: this laptop has no
Docker (or colima/podman/OrbStack). Static review of `deploy/Dockerfile` found nothing
else wrong: `.python-version` exists, `scripts/arduino_setup.sh` installs
`arduino:avr@1.8.8` + every pin in `fixtures/arduino-libs.txt`, and the pipeline needs
no `.git` at run time. Still to verify on a machine with Docker:
`docker build -f deploy/Dockerfile -t circuit-agent .` then
`docker run --rm circuit-agent uv run --no-sync python -m pipeline "temperature display with an OLED"`
(and the plant-alarm prompt): both should say `compile: ok` once #12 (pipeline compile
step) is merged; before #12, `python -m pipeline` never compiles, so the in-container
check is `docker run --rm circuit-agent ./scripts/compile_fixtures.sh` instead.

**Next:** Kasra (or whoever has Docker / the server): run the two commands above.
