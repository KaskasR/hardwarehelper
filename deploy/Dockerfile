# One image for all five agents; pick the agent with the container command.
#   docker build -f deploy/Dockerfile -t circuit-agent .
#   docker run --env-file /srv/circuit-agent/.env -p 8001:8001 circuit-agent \
#       uv run --no-sync python -m concierge.agent
FROM python:3.12-slim

ARG ARDUINO_CLI_VERSION=1.6.0

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# uv (pinned to the version used to create uv.lock)
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /uvx /usr/local/bin/

# arduino-cli via the official install script, pinned
RUN curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/master/install.sh \
    | BINDIR=/usr/local/bin sh -s "${ARDUINO_CLI_VERSION}"

WORKDIR /app

# Python deps first for layer caching
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PROJECT_ENVIRONMENT=/app/.venv
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev

# AVR core + pinned Arduino libraries (same list as CI)
COPY scripts/arduino_setup.sh scripts/
COPY fixtures/arduino-libs.txt fixtures/
RUN ./scripts/arduino_setup.sh

COPY . .

# Never bake seeds into the image: pass them with --env-file at run time.
ENV AGENT_ENV=prod
CMD ["uv", "run", "--no-sync", "python", "-m", "concierge.agent"]
