"""Concierge logic: start a project and render the final package. Pure: no network, no uagents.

Owner A. The Concierge owns only ProjectState's top-level metadata
(project_id, prompt, fixture_id); it never writes team sections.
"""

from __future__ import annotations

import re
import uuid
from typing import Any

from pydantic import BaseModel

from shared.fixtures import DEFAULT_FIXTURE
from shared.schemas import ProjectState

# ASI:One keeps "@agent1..." / "@handle" mentions at the start of the message text.
_LEADING_MENTIONS = re.compile(r"^(?:\s*@\S+)+")


def clean_prompt(text: str) -> str:
    """Strip leading @mentions and surrounding whitespace from a chat message."""
    return _LEADING_MENTIONS.sub("", text).strip()


# ---------------------------------------------------------------- conversations
# One open conversation per chat sender, while the Concierge waits for answers to the
# Questioner's open questions. It asks at most once, then designs with what it has.

CONVERSATION_TTL_S = 30 * 60
ANSWERS_HEADER = "Answers to follow-up questions:"
HELP_TEXT = "Describe the device you want to build, e.g. 'temperature display with an OLED'."
RESET_TEXT = "OK, starting over. " + HELP_TEXT

_RESET = {"start over", "restart", "reset", "new project", "new"}
_SKIP = {
    "skip",
    "just build it",
    "build it",
    "go ahead",
    "you decide",
    "whatever",
    "no preference",
    "idk",
    "i don't know",
    "dont care",
    "don't care",
}


class Conversation(BaseModel):
    """Stored in the agent's key-value storage as JSON, keyed by sender address."""

    prompt: str
    questions: list[str]
    state: dict[str, Any]  # ProjectState after the questioner stage, as JSON
    updated_at: float


def _normalized(text: str) -> str:
    return re.sub(r"[^a-z' ]", "", text.lower()).strip()


def wants_reset(text: str) -> bool:
    return _normalized(text) in _RESET


def wants_skip(text: str) -> bool:
    return _normalized(text) in _SKIP


def is_expired(conv: Conversation, now: float) -> bool:
    return now - conv.updated_at > CONVERSATION_TTL_S


def format_questions(questions: list[str]) -> str:
    lines = ["Before I design this, a few quick questions:", ""]
    lines += [f"{i}. {q}" for i, q in enumerate(questions, 1)]
    lines += ["", "Answer in one message, or say **skip** and I'll use sensible defaults."]
    return "\n".join(lines)


def merge_answers(prompt: str, questions: list[str], answers: str) -> str:
    """Original request plus the user's answers, as the prompt for a second Questioner run.

    The first line stays the original request (it's the package title).
    """
    asked = "\n".join(f"- {q}" for q in questions)
    return f"{prompt}\n\n{ANSWERS_HEADER}\nQuestions asked:\n{asked}\nUser's answers: {answers}"


def title(state: ProjectState) -> str:
    return state.prompt.splitlines()[0] if state.prompt else ""


# Scaffold only: keyword -> fixture. Replaced by the real Questioner flow later.
_KEYWORDS = {
    "plant_alarm": ("plant", "moisture", "soil", "water", "buzzer"),
    "temp_oled": ("temperature", "temp", "thermometer", "oled", "display", "screen"),
}


def pick_fixture(prompt: str) -> str:
    """Closest canned fixture for a prompt (most keyword hits; ties -> default)."""
    text = prompt.lower()
    scores = {fid: sum(word in text for word in words) for fid, words in _KEYWORDS.items()}
    best = max(scores, key=lambda fid: scores[fid])
    return best if scores[best] > 0 else DEFAULT_FIXTURE


def new_project(prompt: str, project_id: str | None = None) -> ProjectState:
    return ProjectState(
        project_id=project_id or uuid.uuid4().hex[:12],
        prompt=prompt,
        fixture_id=pick_fixture(prompt),
    )


def spec_is_live(state: ProjectState) -> bool:
    spec = state.questioner.spec
    return spec is not None and spec.source != "FIXTURE"


def render_package(state: ProjectState) -> str:
    """Human-readable final package, used by the CLI and as the ASI:One chat reply."""
    out: list[str] = [f"# Circuit design: {title(state)}", ""]
    if state.fixture_id:
        demo = "parts, wiring and firmware" if spec_is_live(state) else "everything"
        out += [
            f"_Demo data for {demo} (fixture `{state.fixture_id}`): "
            "no real part numbers or prices._",
            "",
        ]

    spec = state.questioner.spec
    if spec:
        out += ["## Spec", spec.summary, f"- Board: {spec.board}", f"- Power: {spec.power}"]
        out += [f"- Requirement: {r}" for r in spec.requirements]
        out += [f"- Assumption: {a.text} ({a.reason})" for a in state.questioner.assumptions]
        out.append("")

    if state.builder.bom:
        out += [
            "## Parts list",
            "| Ref | Role | Prototype part | Chip | LCSC | Price | Stock |",
            "|---|---|---|---|---|---|---|",
        ]
        for b in state.builder.bom:
            price = f"${b.pcb.unit_price_usd:.2f}" if b.pcb.unit_price_usd is not None else "?"
            stock = str(b.pcb.stock) if b.pcb.stock is not None else "?"
            out.append(
                f"| {b.ref} | {b.role} | {b.prototype.breakout_name} | {b.pcb.chip} "
                f"| {b.pcb.lcsc} | {price} | {stock} |"
            )
        out.append("")

    if state.ideator.part_choices:
        out.append("## Why these parts")
        out += [f"- **{p.name}**: {p.reason}" for p in state.ideator.part_choices]
        out.append("")

    if state.builder.wiring:
        out += ["## Wiring", "| Uno pin | Part | Part pin | Net |", "|---|---|---|---|"]
        out += [
            f"| {w.board_pin} | {w.part_ref} | {w.part_pin} | {w.net} |"
            for w in state.builder.wiring
        ]
        out.append("")

    fw = state.builder.firmware
    if fw:
        libs = ", ".join(fw.libraries) or "none"
        out += [
            "## Firmware",
            f"Sketch `{fw.sketch_name}` - compile: {fw.compile_status} - libraries: {libs}",
            "```cpp",
            fw.sketch.rstrip(),
            "```",
            "",
        ]

    if state.ideator.feature_ideas:
        out.append("## Feature ideas")
        out += [f"- **{f.title}**: {f.description}" for f in state.ideator.feature_ideas]
        out.append("")

    if state.reviewer.issues:
        out.append("## Reviewer notes")
        out += [f"- [{i.severity}] {i.check}: {i.message}" for i in state.reviewer.issues]
        out.append("")

    return "\n".join(out).rstrip() + "\n"
