"""BOM and datasheet facts from the Ideator's part choices plus the parts library.

Owner B. Pure: no network, no subprocess. Every value comes from library/ YAML; "TODO"
strings become None where the schema allows it, and nothing is filled from memory.
"""

from __future__ import annotations

from library.schema import TODO, Board, Module
from shared.schemas import BomLine, DatasheetFact, PartChoice, PcbPart, PrototypePart

BOARD_REF = "U1"
BOARD_ROLE = "microcontroller board"


def _none_if_todo(value: str) -> str | None:
    return None if value == TODO else value


def board_chip_label(board: Board) -> str:
    """PCB-side chip of the board line. Its LCSC number is the bare microcontroller, not
    the board, so say so: the prototype uses the board, bought separately."""
    return (
        f"{board.chip} (bare chip for a custom PCB; prototype: buy the {board.breakout.name} board)"
    )


def known_choices(part_choices: list[PartChoice], modules: dict[str, Module]) -> list[PartChoice]:
    """Choices whose module_id is in the library, in order. Unknown ids are skipped; the
    Reviewer flags them at the ideator handoff."""
    return [c for c in part_choices if c.module_id in modules]


def parts(
    bom: list[BomLine], part_choices: list[PartChoice], modules: dict[str, Module]
) -> list[tuple[BomLine, Module]]:
    """Pair each non-board BOM line with its library module (same order as build_bom)."""
    lines = [b for b in bom if b.ref != BOARD_REF]
    return [
        (line, modules[c.module_id])
        for line, c in zip(lines, known_choices(part_choices, modules), strict=False)
    ]


def build_bom(
    part_choices: list[PartChoice], modules: dict[str, Module], board: Board
) -> list[BomLine]:
    """Board first (U1), then one line per known part choice, refs <prefix><n>."""
    bom = [
        BomLine(
            ref=BOARD_REF,
            role=BOARD_ROLE,
            qty=1,
            prototype=PrototypePart(
                breakout_name=board.breakout.name,
                buy_link=_none_if_todo(board.breakout.buy_link),
            ),
            pcb=PcbPart(
                chip=board_chip_label(board),
                lcsc=board.lcsc,
                jlcpcb_class=_none_if_todo(board.jlcpcb_class),
            ),
            source="LIBRARY",
        )
    ]
    counters: dict[str, int] = {"U": 1}  # U1 is the board
    for choice in known_choices(part_choices, modules):
        m = modules[choice.module_id]
        counters[m.ref_prefix] = counters.get(m.ref_prefix, 0) + 1
        bom.append(
            BomLine(
                ref=f"{m.ref_prefix}{counters[m.ref_prefix]}",
                role=choice.role,
                qty=1,
                prototype=PrototypePart(
                    breakout_name=m.breakout.name,
                    buy_link=_none_if_todo(m.breakout.buy_link),
                ),
                pcb=PcbPart(
                    chip=m.chip,  # literal, even "TODO": the reader should see it is unknown
                    lcsc=m.lcsc,
                    jlcpcb_class=_none_if_todo(m.jlcpcb_class),
                    unit_price_usd=None,  # filled by the LCSC lookup outside core.py
                    stock=None,
                ),
                source="LIBRARY",
            )
        )
    return bom


def build_datasheets(
    bom: list[BomLine], part_choices: list[PartChoice], modules: dict[str, Module]
) -> list[DatasheetFact]:
    """One fact per key_spec of each part's module. The board has none."""
    facts: list[DatasheetFact] = []
    for line, m in parts(bom, part_choices, modules):
        for spec in m.key_specs:
            facts.append(
                DatasheetFact(
                    ref=line.ref,
                    key=spec.name,
                    value=None if spec.value == TODO else str(spec.value),
                    unit=spec.unit,
                    page=spec.page,
                    datasheet_path=_none_if_todo(m.datasheet.path),
                    source="LIBRARY",
                )
            )
    return facts
