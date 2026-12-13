"""Concierge logic: start a project and render the final package. Pure: no network, no uagents.

Owner A. The Concierge owns only ProjectState's top-level metadata
(project_id, prompt, fixture_id); it never writes team sections.
"""

from __future__ import annotations

import json
import re
import uuid
from typing import Any

from pydantic import BaseModel

from shared.fixtures import DEFAULT_FIXTURE
from shared.schemas import ProjectState, QuestionChoices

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


class Reply(BaseModel):
    """One chat reply: text, plus an optional ASI:One card (MetadataContent.metadata)."""

    text: str
    card: dict[str, str] | None = None


class Conversation(BaseModel):
    """Stored in the agent's key-value storage as JSON, keyed by sender address."""

    prompt: str
    questions: list[str]
    state: dict[str, Any]  # ProjectState after the questioner stage, as JSON
    updated_at: float
    # "intake": the message wasn't a device request, so we asked what to build (no state).
    kind: str = "questions"


def _normalized(text: str) -> str:
    return re.sub(r"[^a-z' ]", "", text.lower()).strip()


def wants_reset(text: str) -> bool:
    return _normalized(text) in _RESET


def wants_skip(text: str) -> bool:
    return _normalized(text) in _SKIP


# ---------------------------------------------------------------- not a device request
# Greetings and small talk ("hello", "thanks", "what can you do?") are not designed: the
# Concierge asks what to build instead. Anything else goes to the Questioner, whose prompt
# also asks for details when a message isn't a device request.

_GREETING_WORDS = {
    "hi", "hii", "hey", "heya", "hello", "helo", "hallo", "hola", "yo", "sup", "howdy",
    "greetings", "gm", "morning", "afternoon", "evening", "good", "there", "all",
    "thanks", "thank", "you", "thx", "ty", "cheers", "ok", "okay", "cool", "nice", "great",
    "test", "testing", "ping", "agent", "bot", "friend", "please",
}  # fmt: skip
_SMALL_TALK = {
    "help",
    "start",
    "how are you",
    "how are you doing",
    "whats up",
    "what's up",
    "who are you",
    "what are you",
    "what is this",
    "what can you do",
    "what do you do",
    "how does this work",
    "how do i use this",
    "how do i use you",
    "what can i ask",
    "what can i build",
    "what should i build",
}

INTAKE_INTRO = (
    "Hi! I design small gadgets for an Arduino Uno: a parts list, a wiring table and "
    "firmware that compiles. What would you like to build? Tell me in your own words "
    "(e.g. 'temperature display with an OLED'), or pick below."
)
INTAKE_SKIP_TEXT = "No problem. " + HELP_TEXT
INTAKE_QUESTIONS = [
    "What should your device do?",
    "What should it sense or react to?",
]
INTAKE_CHOICES = [
    QuestionChoices(
        question=INTAKE_QUESTIONS[0],
        options=[
            "Show readings on a display",
            "Sound an alarm",
            "Switch something on or off",
            "Move something",
        ],
    ),
    QuestionChoices(
        question=INTAKE_QUESTIONS[1],
        options=["Temperature or humidity", "Soil moisture", "Motion", "Distance"],
    ),
]


def is_device_request(text: str) -> bool:
    """False for greetings and small talk ("hello", "hey there!", "what can you do?")."""
    norm = " ".join(_normalized(text).replace("'", "").split())
    if not norm or norm in {t.replace("'", "") for t in _SMALL_TALK}:
        return False
    return not all(word in _GREETING_WORDS for word in norm.split())


def intake_reply() -> Reply:
    """Ask what to build, with the same card the Questioner's follow-ups use."""
    lines = [INTAKE_INTRO, ""]
    for i, q in enumerate(INTAKE_QUESTIONS, 1):
        opts = INTAKE_CHOICES[i - 1].options
        lines.append(f"{i}. {q} ({' / '.join(opts)})")
    return Reply(
        text="\n".join(lines),
        card=card_metadata(question_card(INTAKE_QUESTIONS, INTAKE_CHOICES)),
    )


def intake_conversation(prompt: str, now: float) -> Conversation:
    return Conversation(
        prompt=prompt, questions=list(INTAKE_QUESTIONS), state={}, updated_at=now, kind="intake"
    )


def intake_prompt(answers: str) -> str:
    """Card answers to the intake questions -> a device request for the Questioner.

    "What should your device do? -> Sound an alarm; What should it sense...? -> Soil
    moisture; Also: battery" becomes "Sound an alarm, sensing soil moisture (battery)".
    """
    values = {}
    extra = []
    for part in answers.split("; "):
        question, sep, value = part.partition(" -> ")
        if sep and question in INTAKE_QUESTIONS:
            values[question] = value.strip()
        elif part.startswith("Also: "):
            extra.append(part[len("Also: ") :].strip())
        elif part.strip():
            extra.append(part.strip())
    does = values.get(INTAKE_QUESTIONS[0], "")
    senses = values.get(INTAKE_QUESTIONS[1], "")
    prompt = does
    if senses:
        prompt = f"{prompt}, sensing {senses.lower()}" if prompt else f"Sense {senses.lower()}"
    if extra:
        prompt = f"{prompt} ({'; '.join(extra)})" if prompt else "; ".join(extra)
    return prompt


def is_expired(conv: Conversation, now: float) -> bool:
    return now - conv.updated_at > CONVERSATION_TTL_S


def format_questions(questions: list[str], choices: list[QuestionChoices] = ()) -> str:
    """Plain-text questions (with options), readable even where the card doesn't render."""
    options = {c.question: c.options for c in choices}
    lines = ["Before I design this, a few quick questions:", ""]
    for i, q in enumerate(questions, 1):
        opts = options.get(q)
        lines.append(f"{i}. {q}" + (f" ({' / '.join(opts)})" if opts else ""))
    lines += [
        "",
        "Pick your answers in the card, or reply in your own words. "
        "Say **skip** and I'll use sensible defaults.",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------- ASI:One interactive card
# Format: ASI:One "Interactive Cards" (custom card_kind, element tree), checked 2026-12-12
# against innovationlab.fetch.ai/resources/docs/interactive-cards/asi-interactive-cards and
# docs.agentverse.ai .../element-tree-primitives. If the payload doesn't validate, ASI:One
# just shows the text, which is why format_questions() stands on its own.

CARD_SUBMIT = "submit_answers"
CARD_SKIP = "skip_questions"
_OTHER_FIELD = "other"


def _field(i: int) -> str:
    return f"q{i}"


def question_card(questions: list[str], choices: list[QuestionChoices] = ()) -> dict[str, Any]:
    """card_payload for the follow-up questions: a dropdown per question (free text if the
    Questioner gave no options), an optional "anything else" box, Skip and Submit buttons."""
    options = {c.question: c.options for c in choices}
    children: list[dict[str, Any]] = [
        {"type": "text", "value": "Pick what fits, or skip and I'll decide.", "style": "muted"}
    ]
    for i, q in enumerate(questions, 1):
        opts = options.get(q)
        if opts:
            children.append(
                {
                    "type": "input",
                    "name": _field(i),
                    "kind": "select",
                    "label": q,
                    "options": [{"value": o, "label": o} for o in opts],
                }
            )
        else:
            children.append({"type": "input", "name": _field(i), "kind": "text", "label": q})
    children.append(
        {
            "type": "input",
            "name": _OTHER_FIELD,
            "kind": "text",
            "label": "Anything else? (optional)",
            "placeholder": "e.g. battery powered, must be quiet",
        }
    )
    children.append(
        {
            "type": "group",
            "direction": "row",
            "gap": 8,
            "children": [
                {
                    "type": "button",
                    "label": "Skip",
                    "action": {
                        "selection": {"action": CARD_SKIP},
                        "bypass_required_validation": True,
                    },
                },
                {
                    "type": "button",
                    "label": "Design it",
                    "primary": True,
                    "action": {"selection": {"action": CARD_SUBMIT}},
                },
            ],
        }
    )
    return {"root": {"type": "section", "title": "A few quick questions", "children": children}}


def card_metadata(payload: dict[str, Any]) -> dict[str, str]:
    """MetadataContent.metadata for a custom card (all values must be strings)."""
    return {
        "card_protocol_version": "1",
        "requires_card_interaction": "true",
        "card_kind": "custom",
        "card_payload": json.dumps(payload),
        "preferred_drawer_width_px": "540",
    }


def read_card_reply(text: str, questions: list[str]) -> tuple[str, str] | None:
    """Interpret a reply that came from the card.

    Returns ("skip", "") or ("answers", readable answers), or None if the text isn't a card
    reply (then it's the user's own words). Direct @mention replies arrive as JSON; replies
    routed through the ASI:One planner arrive as prose that names the action.
    """
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        data = None
    if isinstance(data, dict) and data.get("action") in (CARD_SKIP, CARD_SUBMIT):
        if data["action"] == CARD_SKIP:
            return "skip", ""
        lines = []
        for i, q in enumerate(questions, 1):
            value = str(data.get(_field(i), "")).strip()
            if value:
                lines.append(f"{q} -> {value}")
        other = str(data.get(_OTHER_FIELD, "")).strip()
        if other:
            lines.append(f"Also: {other}")
        return ("answers", "; ".join(lines)) if lines else ("skip", "")
    if CARD_SKIP in text:
        return "skip", ""
    if CARD_SUBMIT in text:
        return "answers", text
    return None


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


def demo_sections(state: ProjectState) -> list[str]:
    """Which parts of the package are canned FIXTURE data (empty when everything is real)."""
    sections = []
    if state.questioner.spec and state.questioner.spec.source == "FIXTURE":
        sections.append("spec")
    if any(p.source == "FIXTURE" for p in state.ideator.part_choices):
        sections.append("parts")
    b = state.builder
    if any(line.source == "FIXTURE" for line in b.bom) or any(
        w.source == "FIXTURE" for w in b.wiring
    ):
        sections.append("parts list and wiring")
    if b.firmware and b.firmware.source == "FIXTURE":
        sections.append("firmware")
    return sections


def render_package(state: ProjectState) -> str:
    """Human-readable final package, used by the CLI and as the ASI:One chat reply."""
    out: list[str] = [f"# Circuit design: {title(state)}", ""]
    demo = demo_sections(state)
    if demo:
        out += [f"_Demo data (canned, not designed for you): {', '.join(demo)}._", ""]

    spec = state.questioner.spec
    if spec:
        out += ["## Spec", spec.summary, f"- Board: {spec.board}", f"- Power: {spec.power}"]
        out += [f"- Requirement: {r}" for r in spec.requirements]
        if spec.threshold:
            t = spec.threshold
            what = f"{t.reading} " if t.reading else ""
            out.append(f"- Trigger: {what}{t.direction} {t.value:g} {t.unit}")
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

    if state.ideator.uncovered:
        out += [
            "## Not covered by the parts library yet",
            "The design needs these, but no module in our parts library provides them yet, "
            "so they're missing from the parts list and wiring:",
        ]
        out += [f"- {item}" for item in state.ideator.uncovered]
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
        if fw.notes:
            out += ["## Before you upload"] + [f"- {n}" for n in fw.notes] + [""]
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
