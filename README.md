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

**Talk to it:** message the Concierge on ASI:One / Agentverse (Chat with Agent), e.g.
*"temperature display with an OLED"*. It's the only agent users talk to; it calls the
other four. Agents run on the team's machine, so they answer while it's online.

| Agent | Name | Role | Address |
|---|---|---|---|
| **Concierge** | `concierge-dev-kasra` | Chat Protocol front door; asks follow-ups, coordinates the teams | `agent1qdzfju0sapzjzs7jfxy828hmdl8lnk8k4y9vu0vlsfy2lmcu499yys9xc9k` |
| Questioner | `questioner-dev-kasra` | Clarifying questions → spec | `agent1q2a2na50lw5mgzzhn364nuwpxlxygln7nhsw6kw0jflw4vx6k937w3t2scx` |
| Ideator | `ideator-dev-kasra` | Picks parts from the curated library, suggests features | `agent1qfgty7m47n9s2hv6e6qan5sa6r4zgfsynlwfsmj7908jd29sdgl7shqgm6f` |
| Builder | `builder-dev-kasra` | BOM, datasheets, wiring, firmware, compile | `agent1qgrz8dqnshvetlg7zmvkz5tcq7fjn0fr9y8e6fcxaxyvzsv8n73d2vxgt05` |
| Reviewer | `reviewer-dev-kasra` | Plain-code checks at every handoff | `agent1qv6v9w7kqsxvyt0hc8xgjrgd5sjyuf8p26xks6r6s6qu823p9jyassggqrh` |

Concierge on Agentverse: https://agentverse.ai/agents/details/agent1qdzfju0sapzjzs7jfxy828hmdl8lnk8k4y9vu0vlsfy2lmcu499yys9xc9k/profile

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
