# Agentverse profile for the Concierge (paste-ready)

Our public link is the Concierge in ASI:One, so its Agentverse profile is our storefront:
people see it when they find the agent, and ASI:One uses it to decide when to route a
request to us. This file holds the text to paste into the Agentverse dashboard. The look
(colors, tone) can change later; keep facts in line with `docs/spec.md`.

**Where to paste:** sign in to Agentverse with the account that owns the running Concierge
(today that's Kasra's, `concierge-dev-kasra`, profile:
https://agentverse.ai/agents/details/agent1qdzfju0sapzjzs7jfxy828hmdl8lnk8k4y9vu0vlsfy2lmcu499yys9xc9k/profile)
→ *Agents* → Concierge → edit the avatar, short description, keywords and the **README** tab.
Save, then open the profile link in a private browser window and search ASI:One for
*"arduino circuit design"*.

The agent's technical `name` (`concierge-dev-kasra`) comes from our config
(`shared/config.py`: `concierge-dev-<DEV_NAME>` in dev, plain `concierge` with
`AGENT_ENV=prod`) and is re-registered on every start, so a display name typed into
the dashboard may be overwritten. Changing the code name is a separate change to
`shared/`, which both owners have to approve.

Only the Concierge needs the full profile. For the four team agents, set the name and the
one-line description in the table at the end.

---

## 1. Display name and handle (pick one)

| Name | Handle |
|---|---|
| **Circuit Design Agent** (recommended, matches the repo) | `@circuit-design` |
| Circuit Designer | `@circuit-designer` |
| Arduino Circuit Designer | `@arduino-designer` |

## 2. Short description (one line)

> Describe a gadget in plain words; get a parts list with LCSC numbers, an Arduino Uno wiring table and firmware that compiles.

## 3. Keywords / tags

`arduino`, `electronics`, `circuit design`, `hardware`, `maker`, `parts list`, `BOM`,
`LCSC`, `wiring`, `firmware`, `PCB`, `innovationlab`, `hackathon`

## 4. Avatar brief

Square image, 512×512 PNG, readable at 40 px. A simple chip or circuit-trace icon (for
example a microcontroller outline with a spark or speech bubble) on a solid background.
No text in the image, and no third-party logos (Arduino, LCSC, Fetch.ai).

---

## 5. README (paste everything between the lines into the README tab)

---

![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

# Circuit Design Agent

**Describe a device. Get the parts, the wiring and the firmware.**

Tell me what you want to build in plain words. A team of agents turns it into a design
you can build on an Arduino Uno: what to buy, how to wire it, and code that compiles.

## Try it

Just chat with me. For example:

- *temperature display with an OLED*
- *plant moisture alarm with a buzzer*
- *humidity monitor that beeps above 70%*
- *an alarm* (vague is fine: I'll ask a few quick questions in a card)

## What you get

- **Spec**: what the device does, plus the assumptions I made
- **Parts list**: prototype breakout boards plus the bare chips for a PCB, with LCSC part
  numbers, price and stock where known
- **Why these parts**: one line per part
- **Wiring table**: pin by pin, for the Arduino Uno
- **Firmware**: an Arduino sketch, checked with `arduino-cli compile`
- **Feature ideas**: what to add next
- **Reviewer notes**: anything you should double-check

Example (excerpt; prices and some part numbers are still being filled in):

| Ref | Role | Prototype part | Chip | LCSC |
|---|---|---|---|---|
| U1 | microcontroller board | Arduino Uno R3 | ATmega328P | C33901 |
| U2 | display | 0.96in SSD1306 128x64 I2C OLED module | SSD1306 | C_TODO |
| U3 | temperature sensor | SHT31 temperature/humidity breakout | SHT31 | C80862 |

| Uno pin | Part | Part pin | Net |
|---|---|---|---|
| 5V | U2 | VCC | 5V |
| A4 | U2 | SDA | SDA |
| A5 | U2 | SCL | SCL |
| GND | U2 | GND | GND |

## How it works

```
You ──chat──▶ Concierge ──▶ Questioner ──▶ Ideator ──▶ Builder ──▶ your design
                               │              │           │
                               ▼              ▼           ▼
                        Reviewer checks every handoff (plain code, no LLM)
```

- **Questioner** turns your request into a spec and asks if something's unclear.
- **Ideator** picks parts from a curated library where every spec cites a datasheet.
- **Builder** looks up parts, wires them to the Uno and writes the firmware.
- **Reviewer** checks every step (no pin used twice, no I2C address clashes, the sketch
  compiles) and sends mistakes back to the agent that made them.

## Good to know

- Arduino Uno only, for now.
- Parts come only from our curated library. If something isn't covered yet, I'll say so
  instead of making parts up.
- Unknown part numbers show as `C_TODO` and unknown prices as `?`. I don't guess.

## Links

- Source code: https://github.com/KaskasR/hardwarehelper
- Built for the Merry Shipmas hackathon (Fetch.ai challenge) by @KaskasR and @Andrewwang1003.

---

## 6. Team agents (name + one-line description)

| Agent | Name | Description |
|---|---|---|
| Questioner | Circuit Design: Questioner | Turns a device request into a spec; asks clarifying questions. |
| Ideator | Circuit Design: Ideator | Picks parts from a curated, datasheet-cited library and suggests features. |
| Builder | Circuit Design: Builder | Parts lookup, Arduino Uno wiring and firmware that compiles. |
| Reviewer | Circuit Design: Reviewer | Plain-code checks at every handoff; sends mistakes back. |
