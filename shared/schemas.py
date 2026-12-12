"""Shared data contract for every team.

This is the most important file in the repo. Every agent reads and writes
`ProjectState`, and every section of it has exactly one owning team.

Rules:
- Pydantic v2 only. No uagents imports here (uagents uses pydantic v1 internally;
  transport models live in shared/messages.py and carry JSON).
- Changing this file = a shared/ PR with nothing else in it, approved by both owners.
  Bump SCHEMA_VERSION on any breaking change.
- Never invent real-world values. Unknown LCSC numbers are "C_TODO", unknown prices,
  stock and datasheet values are None, and canned data is tagged source="FIXTURE".
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "0.1.3"
# 0.1.1: QuestionerSection.choices; 0.1.2: IdeatorSection.uncovered;
# 0.1.3: Spec.threshold (Threshold), Firmware.notes

# Where a piece of data came from. FIXTURE = canned demo data (never real),
# LIBRARY = read from library/modules/*.yaml, LIVE = looked up online, LLM = model output.
Source = Literal["FIXTURE", "LIBRARY", "LIVE", "LLM"]

# Teams that own a section of ProjectState. The Concierge owns only the top-level
# metadata (project_id, prompt, fixture_id) and never writes sections.
Team = Literal["questioner", "ideator", "builder", "reviewer"]

LCSC_PATTERN = r"^(C\d+|C_TODO)$"
I2C_ADDRESS_PATTERN = r"^0x[0-9A-Fa-f]{2}$"

UNO_FQBN = "arduino:avr:uno"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------- questioner


class Assumption(_Model):
    text: str
    reason: str


class QuestionChoices(_Model):
    """Suggested answers for one of Spec.open_questions (shown as a dropdown in ASI:One)."""

    question: str = Field(min_length=1, description="Same text as in Spec.open_questions.")
    options: list[str] = Field(min_length=2, max_length=4)


class Threshold(_Model):
    """The level at which a sensor reading turns the alarm/actuator on, given by the user.

    Never invented: if the user gave no level, Spec.threshold stays None and the Builder
    generates a calibration step instead of a number.
    """

    value: float
    unit: str = Field(
        min_length=1,
        description="Unit of `value`, as the sketch measures the reading, e.g. 'C', '%RH', "
        "'raw' (10-bit analogRead). The Builder only uses it if it matches the reading's unit.",
    )
    direction: Literal["above", "below"] = Field(
        description="Alarm while the reading is above / below `value`."
    )
    reading: str | None = Field(
        default=None,
        description="Which sensor reading it applies to, e.g. 'moisture' or 'temperature'; "
        "None = the design's first sensor reading.",
    )


class Spec(_Model):
    summary: str = Field(min_length=1)
    board: Literal["arduino:avr:uno"] = UNO_FQBN
    power: str = Field(description="How the device is powered, e.g. 'USB 5V'.")
    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
    requirements: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    threshold: Threshold | None = Field(
        default=None, description="Alarm trigger level from the user; None = not given."
    )
    source: Source


# ---------------------------------------------------------------- ideator


class Alternative(_Model):
    name: str
    why_not: str


class PartChoice(_Model):
    role: str = Field(description="What the part does in this design, e.g. 'display'.")
    module_id: str = Field(description="File stem of library/modules/<module_id>.yaml.")
    name: str
    reason: str = Field(min_length=1)
    alternatives: list[Alternative] = Field(default_factory=list)
    i2c_address: str | None = Field(default=None, pattern=I2C_ADDRESS_PATTERN)
    source: Source


class FeatureIdea(_Model):
    title: str
    description: str
    extra_parts: list[str] = Field(default_factory=list)
    source: Source


# ---------------------------------------------------------------- builder


class PrototypePart(_Model):
    """Breadboard side of the BOM: a breakout/module you can buy today."""

    breakout_name: str
    buy_link: str | None = None


class PcbPart(_Model):
    """PCB side of the BOM: the bare chip as stocked by LCSC / assembled by JLCPCB."""

    chip: str
    lcsc: str = Field(default="C_TODO", pattern=LCSC_PATTERN)
    jlcpcb_class: Literal["basic", "extended"] | None = None
    unit_price_usd: float | None = Field(default=None, ge=0)
    stock: int | None = Field(default=None, ge=0)


class BomLine(_Model):
    ref: str = Field(description="Reference used in wiring rows, e.g. 'U2'.")
    role: str
    qty: int = Field(ge=1)
    prototype: PrototypePart
    pcb: PcbPart
    source: Source


class DatasheetFact(_Model):
    ref: str = Field(description="BOM ref this fact is about.")
    key: str = Field(description="e.g. 'supply_voltage_max'.")
    value: str | None = None
    unit: str | None = None
    page: int | None = Field(default=None, ge=1)
    datasheet_path: str | None = None
    source: Source


Signal = Literal[
    "power", "ground", "i2c_sda", "i2c_scl", "digital", "analog", "pwm", "spi", "uart", "onewire"
]


class WiringRow(_Model):
    """One wire. `board_pin` is the Uno side; `part_ref`/`part_pin` is the module side."""

    net: str
    board_pin: str = Field(description="Uno pin, e.g. 'D8', 'A0', '5V', 'GND', 'SDA'.")
    part_ref: str
    part_pin: str
    signal: Signal
    source: Source


class Firmware(_Model):
    sketch_name: str
    sketch: str = Field(description="Full .ino source text.")
    libraries: list[str] = Field(default_factory=list, description="'Name@version' entries.")
    compile_status: Literal["not_run", "ok", "failed"] = "not_run"
    compiler_output: str = ""
    gist_url: str | None = None
    notes: list[str] = Field(
        default_factory=list,
        description="Plain-language notes for the user, e.g. a calibration step to do first.",
    )
    source: Source


class Quote(_Model):
    pcb_parts_total_usd: float | None = None
    missing_prices: list[str] = Field(default_factory=list, description="BOM refs with no price.")
    notes: str = ""
    source: Source


# ---------------------------------------------------------------- reviewer


class Issue(_Model):
    check: str = Field(description="Name of the reviewer check that raised it.")
    team: Team = Field(description="Team that owns the fix.")
    severity: Literal["error", "warning"] = "error"
    message: str
    ref: str | None = Field(default=None, description="Offending item, e.g. a BOM ref or pin.")


# ---------------------------------------------------------------- state


class QuestionerSection(_Model):
    spec: Spec | None = None
    assumptions: list[Assumption] = Field(default_factory=list)
    choices: list[QuestionChoices] = Field(default_factory=list)


class IdeatorSection(_Model):
    part_choices: list[PartChoice] = Field(default_factory=list)
    feature_ideas: list[FeatureIdea] = Field(default_factory=list)
    uncovered: list[str] = Field(
        default_factory=list,
        description="Spec inputs/outputs that no library module provides yet (no part chosen).",
    )


class BuilderSection(_Model):
    bom: list[BomLine] = Field(default_factory=list)
    datasheets: list[DatasheetFact] = Field(default_factory=list)
    wiring: list[WiringRow] = Field(default_factory=list)
    firmware: Firmware | None = None
    quote: Quote | None = None


class ReviewerSection(_Model):
    issues: list[Issue] = Field(default_factory=list)


class ProjectState(_Model):
    schema_version: str = SCHEMA_VERSION
    # Concierge-owned metadata
    project_id: str
    prompt: str
    fixture_id: str | None = Field(default=None, description="Scaffold only: canned data set.")
    # One section per owning team
    questioner: QuestionerSection = Field(default_factory=QuestionerSection)
    ideator: IdeatorSection = Field(default_factory=IdeatorSection)
    builder: BuilderSection = Field(default_factory=BuilderSection)
    reviewer: ReviewerSection = Field(default_factory=ReviewerSection)


SECTION_OWNERS: dict[str, Team] = {
    "questioner": "questioner",
    "ideator": "ideator",
    "builder": "builder",
    "reviewer": "reviewer",
}


class OwnershipError(PermissionError):
    """A team tried to write a section (or field) it does not own."""


def section_fields(team: str) -> set[str]:
    """Field names a team is allowed to write."""
    if team not in SECTION_OWNERS:
        raise OwnershipError(f"{team!r} owns no section of ProjectState")
    section_cls = ProjectState.model_fields[team].annotation
    return set(section_cls.model_fields)


def apply_result(state: ProjectState, team: str, updates: dict[str, Any]) -> ProjectState:
    """Return a new state with `updates` written into `team`'s section.

    Raises OwnershipError if `team` owns no section or any key belongs to another
    section. Raises pydantic.ValidationError if the values don't fit the schema.
    The input state is never mutated.
    """
    allowed = section_fields(team)
    foreign = set(updates) - allowed
    if foreign:
        raise OwnershipError(
            f"{team!r} may only write {sorted(allowed)}; refused {sorted(foreign)}"
        )
    current = getattr(state, team)
    merged = {**current.model_dump(), **updates}
    new_section = type(current).model_validate(merged)
    return state.model_copy(update={team: new_section})
