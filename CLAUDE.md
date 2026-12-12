# CLAUDE.md — read this first, every session

## Project

**Circuit Design Agent** — Merry Shipmas hackathon, Fetch.ai challenge.
Build week Dec 12–19, 2026. **Submissions close Sat Dec 19, 11:59 PM PT.**

A user describes a device in ASI:One ("temperature display with an OLED screen") and
gets back: a parts list with real LCSC part numbers and prices, a wiring table, Arduino
Uno firmware that compiles, and feature ideas.

Fetch.ai requirements: agents built with uAgents and registered on Agentverse; the
Concierge implements the Agent Chat Protocol so it's usable from ASI:One; no custom
frontend; public GitHub repo with run/test instructions.

Two developers, each coding with Claude Code in parallel. The rules below exist to
prevent merge conflicts and lost context. Follow them exactly.

## Architecture

```
ASI:One ──chat──▶ Concierge ──▶ Questioner ──▶ Ideator ──▶ Builder ──▶ final package
                  (state)          │              │            │
                                   ▼              ▼            ▼
                                Reviewer checks at every handoff (plain code, no LLM)
                                error → back to the owning team, max 2 retries
```

| Agent | Job | Writes in ProjectState |
|---|---|---|
| Concierge | Front door (Chat Protocol), holds project state, calls teams in order | top-level metadata only |
| Questioner | Clarifying questions → spec | `questioner`: spec, assumptions |
| Ideator | Picks parts from `library/`, suggests features | `ideator`: part_choices, feature_ideas |
| Builder | Price/stock lookup, datasheets, wiring, firmware, arduino-cli compile | `builder`: bom, datasheets, wiring, firmware, quote |
| Reviewer | `reviewer/checks.py`, one function per handoff | `reviewer`: issues |

Key files:
- `shared/schemas.py` — the data contract. `apply_result(state, team, updates)` raises
  `OwnershipError` if a team writes a section it doesn't own.
- `shared/messages.py` — uAgents transport models (`Task`, `Result`, `Issue`) carrying
  `project_id` + JSON payload. uAgents models are pydantic **v1**; schemas are **v2**,
  so messages carry JSON strings, never schema objects.
- `<team>/core.py` — pure logic. `<team>/agent.py` — thin uAgent wrapper.
- `pipeline.py` — runs everything in-process with the Reviewer + retry rule. This is how
  we test without agents or network.
- `fixtures/` — canned demo data (`temp_oled`, `plant_alarm`). Current cores return it.
- `library/modules/*.yaml` — curated parts; format in `library/README.md`.

## Ownership

| Folder | Owner |
|---|---|
| `concierge/`, `questioner/`, `ideator/` | **Owner A — @KaskasR** |
| `builder/`, `reviewer/`, `library/` | **Owner B — @Andrewwang1003** |
| `shared/`, `pyproject.toml`, `uv.lock` | Both (shared PR rules apply) |
| `pipeline.py`, `tests/`, `fixtures/`, `docs/`, `scripts/`, `deploy/`, `.github/`, root files | Co-owned; keep changes small and mention them in handoff |

## How to run

```bash
./scripts/setup.sh                                              # deps + private .env + Arduino libs
./scripts/run_agents.sh                                         # all five agents (CONCIERGE_MODE=agents)
uv run pytest                                                   # all tests
uv run pytest builder                                           # one team's tests
uv run ruff check && uv run ruff format .                       # lint + format
uv run python -m pipeline "temperature display with an OLED"   # full flow, no network
uv run python -m concierge.agent                                # one agent (any team name)
./scripts/arduino_setup.sh && ./scripts/compile_fixtures.sh     # compile sketches
```

## Rules

1. **Start every session:** `git pull --rebase origin main`, read this file, read the
   5 newest handoff notes: `ls docs/handoff/*.md | grep -v README | sort | tail -5`
   (older notes: the archive `docs/handoff.md`, newest at its top).
2. **Plan first** and wait for confirmation before editing.
3. **Only edit your owner's folders.** If something outside them needs changing, stop
   and say so (name the file and the change) instead of editing it.
4. **Changes to `shared/` go in their own PR with nothing else;** both owners approve.
   Bump `SCHEMA_VERSION` on breaking schema changes.
5. **One branch per task**, named `<name>/<short-task>` (e.g. `kasra/questioner-llm`);
   small PRs; squash merge; no branch lives longer than a day.
6. **Before a PR:** `uv run ruff check`, `uv run pytest`, and add a handoff note as a
   **new file** `docs/handoff/YYYY-MM-DD-HHMM-<branch-with-dashes>.md` (what changed,
   what's broken, what's next; template in `docs/handoff/README.md`). Never edit another
   PR's note. Run `uv run ruff format .` too; CI checks formatting.
7. **Never commit `.env`, seeds or API keys.** Prod seeds live only on the server: two
   processes with the same seed share one agent address and steal each other's messages.
8. **`core.py` stays pure:** no network, no uagents. Network calls and subprocesses
   (LCSC lookups, arduino-cli) go in separate modules called from `agent.py`.

Also:
- **Never invent real-world data.** Unknown LCSC numbers are `"C_TODO"`; unknown prices,
  stock and datasheet values are `null`; canned data is tagged `source: "FIXTURE"`.
  Library specs need a datasheet page citation or stay `TODO`.
- New Arduino libraries: pin `Name@version` in `fixtures/arduino-libs.txt` (CI and the
  Dockerfile both install from it).
- Don't edit `CHANGELOG.md` or `docs/handoff.md` in PRs (both are shared hot spots that
  conflict). The changelog is written once per release from `git log` and the notes.
