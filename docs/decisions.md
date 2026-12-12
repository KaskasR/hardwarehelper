# Decisions

Short records of choices we don't want to re-argue. Newest at the bottom. To change one,
add a new entry that supersedes it; don't rewrite history.

Format: `## D<n>: title` · date · status · decision · why.

## D1: Arduino Uno only
2026-12-12 · accepted
All designs target the Arduino Uno (`arduino:avr:uno`).
**Why:** one board keeps pin rules, voltage rules and the compile step simple and
testable in a week; it's what most beginners own.

## D2: Curated parts library
2026-12-12 · accepted
The Ideator picks only from `library/modules/*.yaml`, never from open-ended search.
**Why:** every part has a known Arduino library, pinout, I2C address and gotchas, so
generated wiring and firmware can actually work. Unverified fields stay `TODO`.

## D3: Two-column BOM
2026-12-12 · accepted
Each BOM line has a prototype side (breakout name + buy link, usable today) and a PCB
side (bare chip LCSC C-number, JLCPCB basic/extended, unit price, stock).
**Why:** users build on a breadboard first, then may want a PCB; LCSC data gives real
part numbers and prices for the second step.

## D4: Agents called in order, Reviewer checks at handoffs
2026-12-12 · accepted
The Concierge calls Questioner → Ideator → Builder in sequence. After each stage the
Reviewer runs plain-code checks; an error goes back to the owning team, max 2 retries.
**Why:** a fixed order is easy to debug and demo; deterministic checks catch the
mistakes LLMs make (pin clashes, address clashes) without another LLM call.

## D5: All agents on one always-on server
2026-12-12 · accepted
All five agents run on one Linux server, one process each, prod seeds only there.
**Why:** the Concierge must always be reachable from ASI:One; one server means one
place for seeds, logs and arduino-cli. Two processes with the same seed would steal
each other's messages.
