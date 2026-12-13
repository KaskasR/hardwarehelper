# Circuit Design Agent

![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

Describe a device in plain words on ASI:One, for example "temperature display with an
OLED screen", and a team of Fetch.ai agents designs it for you. You get a parts list
(breakout boards for prototyping, bare chips for a PCB) with LCSC part numbers where
verified and prices/stock via the LCSC Open API when a key is set, a pin-by-pin wiring table for an Arduino Uno, firmware that compiles, and ideas for what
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

## Run it yourself

Needs [uv](https://docs.astral.sh/uv/) (`brew install uv`; it installs Python 3.12 for
you). Optional: [arduino-cli](https://arduino.github.io/arduino-cli/) (`brew install
arduino-cli`) so the firmware is compiled. Optional: an
[ASI:One API key](https://asi1.ai) for LLM-designed specs and parts; without one the
agents fall back to built-in demo data.

```bash
git clone https://github.com/KaskasR/hardwarehelper.git && cd hardwarehelper
./scripts/setup.sh        # deps, a private .env with fresh seeds, Arduino libraries
./scripts/run_agents.sh   # starts all five agents; keep this window open
```

Then, once:

1. Open the **Agent inspector** link printed in `logs/concierge.log` → **Connect** →
   **Mailbox**. Restart `run_agents.sh` (Ctrl+C, run it again).
2. On [agentverse.ai](https://agentverse.ai) → **Agents** → `concierge-dev-<your name>` →
   **Chat with Agent**, and send *temperature display with an OLED*.

Your copy gets its own agents (new seeds = new addresses); the addresses in the table
above are the team's running instance.

## Develop

```bash
uv run pytest                                                  # all tests (no network)
uv run ruff check && uv run ruff format .                      # lint + format
uv run python -m pipeline "temperature display with an OLED"  # whole flow, one process
uv run python -m concierge.agent                               # one agent (any team name)
./scripts/compile_fixtures.sh                                  # compile the demo sketches
uv run python scripts/chat_client.py "an alarm" "skip"       # chat with a running Concierge from the terminal
```

`CONCIERGE_MODE` in `.env`: `agents` (setup default) sends each stage to the team agents;
`local` runs every stage inside the Concierge. Server deployment: [deploy/](deploy/).
Contributing (humans and AI assistants): [CLAUDE.md](CLAUDE.md).

## Status

All five agents do real work: the Questioner writes the spec with the ASI:One LLM and asks
follow-up questions (as an interactive card) when a request is vague; the Ideator picks
modules from the curated parts library; the Builder produces the BOM, wiring and Arduino
Uno firmware and compiles it with arduino-cli; the Reviewer checks every handoff in plain
code, and on a Reviewer error the Builder retries (drops failing snippets, moves clashing
pins). The Builder can wire I2C, SPI, UART and OneWire parts as well as analog/digital
pins (no library module uses SPI or UART yet; the DS18B20 uses OneWire). The
firmware alarm uses the spec's threshold (`Spec.threshold`) when there is one, otherwise
the sketch runs in a calibration mode that prints readings.

Limits: the LCSC price/stock lookup is built but needs `LCSC_API_KEY` and
`LCSC_API_SECRET`; without them prices and stock show as unknown (part numbers are filled
where verified, `C_TODO` otherwise). The parts library has 17 modules; anything else is
reported as "not covered".

## Pre-existing code

None. Everything in this repository was written during the Merry Shipmas hackathon
build week (Dec 12–19, 2026). Third-party dependencies (uAgents, pydantic, Adafruit
Arduino libraries, etc.) are used as published packages and are not vendored.
