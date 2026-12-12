# Submission: Circuit Design Agent

Draft write-up and demo script for the Merry Shipmas hackathon (Fetch.ai challenge).
Copy the sections the submission form asks for; edit freely.

## Short description (1-2 sentences)

Describe a gadget in plain words on ASI:One and a team of five Fetch.ai agents designs it
for an Arduino Uno: a parts list with LCSC part numbers, a pin-by-pin wiring table,
firmware that compiles, and ideas for what to add next.

## The problem

Beginners know what they want a gadget to do ("beep when my plant is dry") but get stuck
on which parts to buy, how to wire them without frying anything, and how to write the
firmware. Generic chatbots answer confidently and get pins, I2C addresses and libraries
wrong.

## What we built

A multi-agent system on uAgents, used entirely through ASI:One chat:

- **Concierge**: the front door. Speaks the Agent Chat Protocol, keeps per-user
  conversation state, asks follow-up questions as an **interactive card** when a request
  is vague, and coordinates the other agents with `Task`/`Result` messages.
- **Questioner**: turns the request into a spec (inputs, outputs, requirements,
  assumptions, alarm threshold) with the ASI:One LLM (built-in demo data without an
  `ASI1_API_KEY`). Never invents part types or levels.
- **Ideator**: picks parts only from a curated, source-cited parts library, explains each
  choice and the alternatives, suggests features, and says plainly what the library
  can't cover yet.
- **Builder**: produces the two-column BOM (breakout to buy today, bare chip for a PCB;
  LCSC part numbers where verified, prices/stock via the LCSC Open API when a key is
  set), the wiring table from the Uno's pin file, generates
  the Arduino sketch and compiles it with arduino-cli.
- **Reviewer**: deterministic checks at every handoff (no LLM): pins used twice, I2C
  address clashes, pin capability, power and ground for every module, sketch vs wiring,
  pinned libraries. An error sends the work back to the agent that owns it, up to 2 times.

## What makes it different

- **Checked, not just generated.** Every design passes plain-code checks before the user
  sees it, and every sketch is compiled.
- **Honest data.** Part numbers and datasheet values come from cited sources or stay
  marked unknown; alarm levels are never made up; anything outside the parts library is
  reported, not faked.
- **Real agent architecture.** Five registered agents with clear ownership; the
  Concierge orchestrates them over messages, and the same retry loop runs in-process for
  tests.

## Fetch.ai technology used

uAgents (5 agents), Agentverse registration and mailbox, Agent Chat Protocol with
published manifest, ASI:One interactive cards (custom card, dropdowns + Skip/Submit), the
ASI:One LLM API (`asi1-mini`, structured JSON output), agent-to-agent messaging
(`send_and_receive`).

## Try it

- Chat with the Concierge: see the README's agent table (address + Agentverse link).
- Run it yourself: `./scripts/setup.sh` then `./scripts/run_agents.sh` (README).

## Limitations and next steps

Uno only; the parts library covers a curated set of common modules (growing); live LCSC
prices need an approved LCSC API key. The Concierge handles several users' designs
concurrently.

## Team

Kasra Rategh (@KaskasR): Concierge, Questioner, Ideator. Andrew Wang (@Andrewwang1003):
Builder, Reviewer, parts library. Both built with Claude Code.

---

# Demo video script (about 2.5 minutes)

**Before recording:** agents running (`caffeinate -i ./scripts/run_agents.sh`), Agentverse
chat with the Concierge open, a terminal showing `logs/` visible on the side, browser zoom
up. Do one warm-up run (the first compile is slow).

| Time | Show | Say |
|---|---|---|
| 0:00 | Title slide or README | "Beginners know what they want a gadget to do, but not which parts, how to wire them, or how to code it. We built a team of Fetch.ai agents that designs it for you." |
| 0:15 | Architecture diagram (CLAUDE.md) | "Five uAgents: a Concierge you talk to on ASI:One, and four specialists: Questioner, Ideator, Builder and a Reviewer that checks every step in plain code." |
| 0:35 | Chat: type **an alarm** | "A vague request…" |
| 0:45 | The interactive card appears; pick *Door opening*, *Sound*; click Design it | "…gets a few quick questions as an interactive card, right inside ASI:One." |
| 1:00 | Terminal logs scroll: questioner → reviewer → ideator → reviewer → builder → reviewer | "Behind the scenes the Concierge messages each agent in turn; the Reviewer checks every handoff and sends mistakes back." |
| 1:15 | The reply: spec, parts list with LCSC numbers, why these parts | "Parts come only from our curated, cited library: here's the PCB part number, and why each part was chosen." |
| 1:35 | Scroll to wiring table and sketch, "compile: ok" | "A pin-by-pin wiring table, and Arduino firmware that actually compiled." |
| 1:50 | New chat: **humidity monitor that beeps above 70%** → reply shows "Trigger: humidity above 70 %RH" (needs `ASI1_API_KEY` set; without it the Questioner uses demo data) | "Your numbers go straight into the firmware; if you don't give one, it adds a calibration step instead of guessing." |
| 2:10 | New chat: **a robot car** → "Not covered by the parts library yet" | "And when it can't do something, it says so instead of making parts up." |
| 2:25 | README / repo | "Open source, one-command setup, five agents on Agentverse. Thanks!" |
