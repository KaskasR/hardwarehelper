# Agentverse profile for the Concierge (paste-ready)

Our public link is the Concierge in ASI:One, so its Agentverse profile is our storefront:
people see it when they find the agent, and ASI:One uses it to decide when to route a
request to us. This file holds the text to paste into the Agentverse dashboard. The look
(colors, tone) can change later; keep facts in line with `docs/spec.md`. Facts below were
checked against `main` at the commit named in this PR's handoff note.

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
`LCSC`, `wiring`, `firmware`, `I2C`, `sensors`, `PCB`, `innovationlab`, `hackathon`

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
- *humidity monitor with a buzzer*
- *motion-activated relay*
- *an alarm* (vague is fine: I'll ask a few quick questions in a card)

## What you get

- **Spec**: what the device does, plus the assumptions I made
- **Parts list**: prototype breakout boards plus the bare chips for a PCB, with LCSC part
  numbers where confirmed (`C_TODO` otherwise); price and stock come live from LCSC when
  an LCSC API key is configured, otherwise they show `?`
- **Why these parts**: one line per part
- **Wiring table**: pin by pin, for the Arduino Uno (I2C bus, SPI, UART via SoftwareSerial,
  OneWire, analog, digital and PWM pins)
- **Firmware**: an Arduino sketch generated from your design, with pinned library versions,
  compiled with `arduino-cli`. Alarms come in calibration mode: the sketch prints the
  readings over Serial and you set the trigger level; I don't guess a number
- **Feature ideas**: what to add next
- **Reviewer notes**: anything you should double-check

Example (excerpt for *temperature display with an OLED*, run without an LCSC key):

| Ref | Role | Prototype part | Chip | LCSC | Price | Stock |
|---|---|---|---|---|---|---|
| U1 | microcontroller board | Arduino Uno R3 | ATmega328P | C33901 | ? | ? |
| U2 | display | DFRobot DFR0486 Gravity: I2C OLED-128x64 Display (0.96in, SSD1306) | SSD1306 | C_TODO | ? | ? |
| U3 | temperature sensor | Adafruit Sensirion SHT31-D Temperature & Humidity Sensor (product 2857, STEMMA QT) | SHT31 | C80862 | ? | ? |

| Uno pin | Part | Part pin | Net |
|---|---|---|---|
| 5V | U2 | VCC | 5V |
| A5 | U2 | SCL | SCL |
| A4 | U2 | SDA | SDA |
| A5 | U3 | SCL | SCL |
| A4 | U3 | SDA | SDA |

Libraries: Adafruit SSD1306@2.5.18, Adafruit GFX Library@2.0.1, Adafruit BusIO@1.17.4,
Adafruit SHT31 Library@2.2.2.

## How it works

```
You ──chat──▶ Concierge ──▶ Questioner ──▶ Ideator ──▶ Builder ──▶ your design
                               │              │           │
                               ▼              ▼           ▼
                        Reviewer checks every handoff (plain code, no LLM)
```

- **Questioner** turns your request into a spec. If the request is vague, I ask a few
  follow-up questions first.
- **Ideator** picks parts from a curated library where every spec cites a datasheet, and
  only the parts your spec asks for.
- **Builder** looks up parts, wires them to the Uno, generates the firmware and compiles
  it with arduino-cli.
- **Reviewer** checks every step in plain code: no pin used twice, no I2C address clashes,
  pins that can do the job, every module powered, the sketch matches the wiring and
  compiles, libraries pinned, and a warning where a part's logic voltage isn't verified
  for the Uno's 5V. Errors go back to the agent that made them (up to 2 retries); on a
  retry the Builder moves clashing pins or drops the code snippet that broke the compile.

## Good to know

- Arduino Uno only, for now.
- Parts come only from our curated library: 11 modules today (growing): Arduino-ready
  boards for an LED, push button, relay, PIR motion sensor, light sensor (LDR), SG90
  servo, DS18B20 temperature probe, SHT31 temperature/humidity sensor, SSD1306 OLED,
  active buzzer and capacitive soil moisture sensor. If something isn't covered yet,
  I'll say so instead of making parts up.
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
| Builder | Circuit Design: Builder | Parts list with LCSC lookup, Arduino Uno wiring, generated firmware compiled with arduino-cli. |
| Reviewer | Circuit Design: Reviewer | Plain-code checks at every handoff (pins, I2C addresses, power, sketch vs wiring); sends mistakes back. |
