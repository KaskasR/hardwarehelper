"""Questioner: turn the user's prompt into a Spec + assumptions. Pure: no network, no uagents.

Owner A. Writes only ProjectState.questioner (spec, assumptions).

The LLM call itself lives in questioner/llm.py. This module builds the request
(`build_messages`, `SPEC_SCHEMA`), validates the reply (`parse_response`), and keeps the
fixture fallback (`run`) used when no API key is configured.
"""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import ValidationError

from shared.fixtures import DEFAULT_FIXTURE, load_json
from shared.schemas import Assumption, Issue, ProjectState, QuestionChoices, Spec

TEAM = "questioner"


class SpecParseError(ValueError):
    """The LLM reply could not be turned into a valid Spec."""


_STR_LIST = {"type": "array", "items": {"type": "string"}}

# Strict JSON schema for the LLM reply: every property required, no extras.
SPEC_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "summary",
        "power",
        "inputs",
        "outputs",
        "requirements",
        "open_questions",
        "assumptions",
        "threshold",
    ],
    "properties": {
        "summary": {"type": "string", "description": "One or two sentences: what the device does."},
        "threshold": {
            "type": "object",
            "additionalProperties": False,
            "description": "The sensor level that turns the alarm/output on, only if the user "
            "gave one. given=false (and dummy other fields) when they did not.",
            "required": ["given", "value", "unit", "direction", "reading"],
            "properties": {
                "given": {"type": "boolean"},
                "value": {"type": "number"},
                "unit": {"type": "string", "description": "e.g. 'C', '%RH', '%', 'raw'."},
                "direction": {"type": "string", "enum": ["above", "below"]},
                "reading": {"type": "string", "description": "e.g. 'temperature', 'moisture'."},
            },
        },
        "power": {"type": "string", "description": "How it is powered, e.g. 'USB 5V'."},
        "inputs": {**_STR_LIST, "description": "Sensors/inputs, by function, no part numbers."},
        "outputs": {**_STR_LIST, "description": "Displays/actuators/outputs, by function."},
        "requirements": {**_STR_LIST, "description": "Concrete, testable behaviours."},
        "open_questions": {
            "type": "array",
            "description": "Things only the user can decide, each with likely answers.",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["question", "options"],
                "properties": {
                    "question": {"type": "string"},
                    "options": {**_STR_LIST, "description": "2-4 short likely answers."},
                },
            },
        },
        "assumptions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["text", "reason"],
                "properties": {"text": {"type": "string"}, "reason": {"type": "string"}},
            },
        },
    },
}

SYSTEM_PROMPT = """\
You are the Questioner in a team that designs small electronics projects for beginners.
Turn the user's device description into a short, buildable spec.

Hard constraints:
- The board is always an Arduino Uno (5V logic). Do not suggest other boards.
- Describe inputs and outputs by function (e.g. "temperature sensor", "128x64 OLED display"),
  never by part number, brand or price. Another agent picks the parts.
- Do not choose part types or technologies either (e.g. active vs passive buzzer,
  resistive vs capacitive sensor, LCD vs OLED unless the user named it). That is the
  parts agent's job; assumptions are about behaviour and use, not components.
- Keep it small: the simplest device that does what the user asked. Do not add
  inputs, outputs or features the user did not ask for (another agent suggests extras):
  no status/power LEDs, extra buttons, displays, Bluetooth or wireless unless requested.
  Every input and output must be needed for what the user described.
- Requirements must not contradict each other.
- If the description includes the user's answers to follow-up questions, use them
  and leave open_questions empty: the user will not be asked a second time.
- Requirements must be concrete and testable (e.g. "update the reading every second").
- Small details the user left open (units, refresh rate, power source, thresholds):
  pick a sensible default and record it as an assumption with a reason.
- But if the request does not say what the device should sense or do (its core purpose
  is vague, e.g. "something for my desk", "an alarm"), do NOT invent one. Ask 1-3 short,
  concrete questions in open_questions and keep the rest of the spec minimal.
- If the message is not a device request at all (a greeting, small talk, a question
  about something unrelated), do NOT design anything: leave inputs and outputs empty,
  set the summary to "Not a device request yet", and ask what they want to build in
  open_questions (what the device should do, what it should sense or react to).
- Never more than 3 open questions. A clear request needs none.
- Give each open question 2-4 short, distinct answer options (a few words each) that
  cover the most likely choices. The user can still type something else.

Thresholds (when a sensor level switches something on, e.g. an alarm or a relay):
- If the user stated the level ("above 70%", "below 18 C"), fill threshold with given=true,
  the number, its unit as the sensor reports it (C, %RH, %, raw), the direction (alarm
  while the reading is above/below it) and which reading it applies to.
- Never invent a level. If none was given, set given=false. If the level really matters
  to the user (an alarm, a heater, a pump), ask for it as one of the open questions, with
  a few typical values as options.

Reply with JSON only, matching the provided schema."""


def build_messages(state: ProjectState, feedback: list[Issue]) -> list[dict[str, str]]:
    """Chat messages for the LLM. On a retry, the Reviewer's issues are appended."""
    user = f"Device description: {state.prompt}"
    if feedback:
        problems = "\n".join(f"- {i.message}" for i in feedback)
        user += f"\n\nA reviewer rejected your previous spec. Fix these problems:\n{problems}"
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def parse_response(text: str) -> dict[str, Any]:
    """Validate an LLM reply into questioner-section updates (source="LLM")."""
    match = _FENCE.match(text)
    if match:
        text = match.group(1)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SpecParseError(f"reply is not JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SpecParseError("reply is not a JSON object")
    try:
        assumptions = [Assumption.model_validate(a) for a in data.pop("assumptions", [])]
        questions, choices = _split_questions(data.pop("open_questions", []))
        threshold = _threshold(data.pop("threshold", None))
        spec = Spec.model_validate(
            {**data, "open_questions": questions, "threshold": threshold, "source": "LLM"}
        )
    except (ValidationError, TypeError, KeyError) as exc:
        raise SpecParseError(f"reply does not match the spec schema: {exc}") from exc
    return {"spec": spec, "assumptions": assumptions, "choices": choices}


def _threshold(raw: Any) -> dict[str, Any] | None:
    """The LLM's threshold object -> Spec.threshold, or None if the user gave none."""
    if not isinstance(raw, dict) or not raw.get("given"):
        return None
    reading = str(raw.get("reading") or "").strip() or None
    return {
        "value": raw["value"],
        "unit": str(raw["unit"]).strip(),
        "direction": raw["direction"],
        "reading": reading,
    }


def _split_questions(items: list[Any]) -> tuple[list[str], list[QuestionChoices]]:
    """Question texts for the Spec, plus usable answer options for the Concierge's card.

    Accepts plain strings too. Options are de-duplicated and capped at 4; a question with
    fewer than 2 usable options is still asked, just without a dropdown.
    """
    questions: list[str] = []
    choices: list[QuestionChoices] = []
    for item in items:
        if isinstance(item, str):
            question, options = item, []
        else:
            question, options = item["question"], item.get("options", [])
        question = question.strip()
        if not question:
            continue
        questions.append(question)
        unique = list(dict.fromkeys(o.strip() for o in options if o and o.strip()))[:4]
        if len(unique) >= 2:
            choices.append(QuestionChoices(question=question, options=unique))
    return questions, choices


def run(state: ProjectState, feedback: list[Issue]) -> dict[str, Any]:
    """Fixture fallback: canned spec for the closest fixture (used without an API key)."""
    data = load_json(state.fixture_id or DEFAULT_FIXTURE, "spec.json")
    return {
        "spec": Spec.model_validate(data["spec"]),
        "assumptions": [Assumption.model_validate(a) for a in data["assumptions"]],
    }
