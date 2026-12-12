"""Ideator: pick parts from library/ and suggest features. Pure: no network, no uagents.

Owner A. Writes only ProjectState.ideator (part_choices, feature_ideas, uncovered).

The LLM call itself lives in ideator/llm.py. This module builds the request
(`catalog_text`, `build_messages`, `ideas_schema`), validates the reply against the
parts library (`parse_response`), and keeps the fixture fallback (`run`) used when no
API key is configured. The library is passed in as `modules` (library.schema.load_all()).

Never invent parts: the LLM may only pick module ids from the library, the part name
comes from the library file, and an I2C address must be one the library cites.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from library.schema import TODO, Module
from shared.fixtures import DEFAULT_FIXTURE, load_json
from shared.schemas import Alternative, FeatureIdea, Issue, PartChoice, ProjectState

TEAM = "ideator"

MIN_IDEAS, MAX_IDEAS = 2, 3


class IdeasParseError(ValueError):
    """The LLM reply could not be turned into valid part choices and feature ideas."""


def _addresses(module: Module) -> list[str]:
    """Cited I2C addresses of a module (TODO placeholders dropped)."""
    return [c.value for c in module.i2c_addresses if c.value and c.value != TODO]


def ideas_schema(module_ids: list[str]) -> dict[str, Any]:
    """Strict JSON schema for the LLM reply; module_id is limited to the library ids."""
    str_list = {"type": "array", "items": {"type": "string"}}
    alternative = {
        "type": "object",
        "additionalProperties": False,
        "required": ["name", "why_not"],
        "properties": {
            "name": {"type": "string", "description": "A part type or another catalog module."},
            "why_not": {"type": "string"},
        },
    }
    part = {
        "type": "object",
        "additionalProperties": False,
        "required": ["role", "module_id", "suitable", "reason", "alternatives", "i2c_address"],
        "properties": {
            "role": {"type": "string", "description": "What the part does, e.g. 'display'."},
            "module_id": {"type": "string", "enum": sorted(module_ids)},
            "suitable": {
                "type": "boolean",
                "description": "false if this module cannot really do this role.",
            },
            "reason": {"type": "string", "description": "Why this module fits the spec."},
            "alternatives": {"type": "array", "items": alternative},
            "i2c_address": {
                "type": "string",
                "description": "One of the module's listed I2C addresses ('' = the first).",
            },
        },
    }
    idea = {
        "type": "object",
        "additionalProperties": False,
        "required": ["title", "description", "extra_parts"],
        "properties": {
            "title": {"type": "string"},
            "description": {"type": "string"},
            "extra_parts": {**str_list, "description": "Extra part types needed, if any."},
        },
    }
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["part_choices", "feature_ideas", "uncovered"],
        "properties": {
            "part_choices": {"type": "array", "items": part},
            "feature_ideas": {"type": "array", "items": idea},
            "uncovered": {
                **str_list,
                "description": "Spec inputs/outputs that no catalog module can provide.",
            },
        },
    }


def catalog_text(modules: Mapping[str, Module]) -> str:
    """Short description of every library module, for the prompt."""
    lines = []
    for mid, m in sorted(modules.items()):
        addrs = ", ".join(_addresses(m)) or "none"
        line = f"- {mid}: {m.name} (category {m.category}, interface {m.interface}, "
        line += f"I2C addresses: {addrs}, logic voltage: {m.logic_voltage})"
        for g in m.gotchas:
            line += f"\n    note: {g.text}"
        lines.append(line)
    return "\n".join(lines)


SYSTEM_PROMPT = f"""\
You are the Ideator in a team that designs small electronics projects for beginners.
Given a device spec, choose the modules to build it with, then suggest extra features.

Hard constraints:
- The board is always an Arduino Uno (5V logic); it is not a part, do not list it.
- Choose modules ONLY from the catalog below, by module_id. Never invent a part.
- One part choice per input/output the spec needs; the simplest set that meets the spec.
  Never add parts the spec didn't ask for (status LEDs, extra buttons...): put those in
  feature_ideas instead.
- Match by function, not by the spec's exact wording: a spec "LCD", "screen" or "display"
  can be covered by any catalog display module (say so in the reason).
- A module must really do the job: a push button is not a joystick or a keypad, a buzzer
  is not a speaker for music, a relay is not a motor driver.
- If no catalog module can provide an input or output in the spec, list that item in
  "uncovered" and choose no part for it. Never use a module for a job it cannot do
  (e.g. a display as a buzzer). An empty part_choices list is fine if nothing fits.
- suitable: true only if the module really does this role; set false otherwise (that
  choice is then dropped and the role reported as not covered). Match the KIND of job:
  a buzzer only makes sound (it is not a light or a display), an LED only makes light,
  a sensor only senses. If you are unsure a module can do the job, set suitable false.
  Reporting a role as not covered is always better than a part that can't do it.
- i2c_address: one of the module's listed I2C addresses ("" means the first one listed;
  always "" if it lists none). No two chosen modules may share an I2C address.
- reason: one sentence on why this module fits this spec (interface, wiring, library).
- alternatives: 0-2 other options (another catalog module or a generic part type, no
  part numbers or prices) and why this design does not use them.
- feature_ideas: {MIN_IDEAS} to {MAX_IDEAS} small, useful extras the user did not ask for.
  extra_parts names any additional part types they need (generic, no part numbers).

Reply with JSON only, matching the provided schema.

Catalog:
"""


def build_messages(
    state: ProjectState, feedback: list[Issue], modules: Mapping[str, Module]
) -> list[dict[str, str]]:
    """Chat messages for the LLM. On a retry, Reviewer issues and previous picks are added."""
    spec = state.questioner.spec
    if spec is None:
        raise IdeasParseError("no spec to choose parts for")
    spec_json = spec.model_dump(exclude={"source", "board"})
    user = f"Device description: {state.prompt}\n\nSpec:\n{json.dumps(spec_json, indent=2)}"
    if state.questioner.assumptions:
        assumed = "\n".join(f"- {a.text}" for a in state.questioner.assumptions)
        user += f"\n\nAssumptions:\n{assumed}"
    if feedback:
        problems = "\n".join(f"- {i.message}" for i in feedback)
        previous = [
            {"role": p.role, "module_id": p.module_id, "i2c_address": p.i2c_address or ""}
            for p in state.ideator.part_choices
        ]
        user += (
            f"\n\nA reviewer rejected your previous choices:\n{json.dumps(previous)}"
            f"\nFix these problems:\n{problems}"
        )
    system = SYSTEM_PROMPT + catalog_text(modules)
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def _pick_address(module: Module, given: str) -> str | None:
    known = _addresses(module)
    given = given.strip()
    if not known:
        if given:
            raise IdeasParseError(f"{module.id} has no I2C address, got {given!r}")
        return None
    if not given:
        return known[0]  # the library lists the default address first
    for addr in known:
        if addr.lower() == given.lower():
            return addr
    raise IdeasParseError(f"{given!r} is not a listed I2C address of {module.id} ({known})")


def parse_response(text: str, modules: Mapping[str, Module]) -> dict[str, Any]:
    """Validate an LLM reply into ideator-section updates (source="LLM").

    Spec items no module provides, and choices the LLM marks unsuitable, go to `uncovered`.
    """
    match = _FENCE.match(text)
    if match:
        text = match.group(1)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise IdeasParseError(f"reply is not JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise IdeasParseError("reply is not a JSON object")
    extra = set(data) - {"part_choices", "feature_ideas", "uncovered"}
    if extra:
        raise IdeasParseError(f"unexpected keys: {sorted(extra)}")

    try:
        raw_parts = list(data["part_choices"])
        raw_ideas = list(data["feature_ideas"])
        uncovered = [str(u).strip() for u in data.get("uncovered", []) if str(u).strip()]
        if not MIN_IDEAS <= len(raw_ideas) <= MAX_IDEAS:
            raise IdeasParseError(f"expected {MIN_IDEAS}-{MAX_IDEAS} ideas, got {len(raw_ideas)}")

        parts = []
        for raw in raw_parts:
            if raw["suitable"] is not True:
                uncovered.append(str(raw["role"]).strip())
                continue
            module = modules.get(raw["module_id"])
            if module is None:
                raise IdeasParseError(f"{raw['module_id']!r} is not in the parts library")
            parts.append(
                PartChoice(
                    role=raw["role"],
                    module_id=module.id,
                    name=module.name,
                    reason=raw["reason"].strip(),
                    alternatives=[Alternative.model_validate(a) for a in raw["alternatives"]],
                    i2c_address=_pick_address(module, raw["i2c_address"]),
                    source="LLM",
                )
            )
        ideas = [FeatureIdea.model_validate({**i, "source": "LLM"}) for i in raw_ideas]
        if not parts and not uncovered:
            raise IdeasParseError("no parts were chosen and nothing is listed as uncovered")
    except (KeyError, TypeError, AttributeError, ValidationError) as exc:
        raise IdeasParseError(f"reply does not match the ideas schema: {exc!r}") from exc

    # dedupe case-/space-insensitively, keep the first wording and order
    seen: set[str] = set()
    unique = []
    for item in uncovered:
        key = " ".join(item.lower().split())
        if key not in seen:
            seen.add(key)
            unique.append(item)
    uncovered = unique
    return {"part_choices": parts, "feature_ideas": ideas, "uncovered": uncovered}


def run(state: ProjectState, feedback: list[Issue]) -> dict[str, Any]:
    """Fixture fallback: canned choices for the closest fixture (used without an API key)."""
    data = load_json(state.fixture_id or DEFAULT_FIXTURE, "part_choices.json")
    return {
        "part_choices": [PartChoice.model_validate(p) for p in data["part_choices"]],
        "feature_ideas": [FeatureIdea.model_validate(f) for f in data["feature_ideas"]],
    }
