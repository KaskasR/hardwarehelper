# Circuit Design Agent

![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

Describe a device in plain words on ASI:One, for example "temperature display with an
OLED screen", and a team of Fetch.ai agents designs it for you. You get a parts list with
LCSC part numbers and prices (breakout boards for prototyping, bare chips for a PCB),
a pin-by-pin wiring table for an Arduino Uno, firmware that compiles, and ideas for what
to add next. A Reviewer agent checks every handoff with plain code (no pin used twice,
no duplicate I2C addresses, the sketch compiles) and sends mistakes back to the agent
that made them.

## Agents

| Agent | Role | Address | Agentverse |
|---|---|---|---|
| Concierge | Chat Protocol front door; holds project state | TBD | TBD |
| Questioner | Clarifying questions → spec | TBD | TBD |
| Ideator | Picks parts from the curated library, suggests features | TBD | TBD |
| Builder | Prices, datasheets, wiring, firmware, compile | TBD | TBD |
| Reviewer | Plain-code checks at every handoff | TBD | TBD |

## Setup

Requires [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 for you).
Compiling sketches also needs [arduino-cli](https://arduino.github.io/arduino-cli/).

```bash
git clone https://github.com/KaskasR/hardwarehelper.git && cd hardwarehelper
uv sync
cp .env.example .env    # set DEV_NAME and one random seed per agent
```

## Run

```bash
# Whole pipeline in-process, no agents or network (uses demo fixtures for now)
uv run python -m pipeline "temperature display with an OLED"

# Tests and lint
uv run pytest
uv run ruff check

# One agent (concierge | questioner | ideator | builder | reviewer)
uv run python -m concierge.agent
# then open the Agent Inspector link from the log -> Connect -> Mailbox

# Compile the fixture sketches for the Uno
./scripts/arduino_setup.sh && ./scripts/compile_fixtures.sh
```

Deploying all five agents to one server: see [deploy/README.md](deploy/README.md).
Contributing (humans and AI assistants): see [CLAUDE.md](CLAUDE.md).

## Status

v0.1.0 is a scaffold: every agent returns canned fixture data (marked `FIXTURE`, with
`C_TODO` part numbers and no prices). Real logic lands during build week.

## Pre-existing code

None. Everything in this repository was written during the Merry Shipmas hackathon
build week (Dec 12–19, 2026). Third-party dependencies (uAgents, pydantic, Adafruit
Arduino libraries, etc.) are used as published packages and are not vendored.
