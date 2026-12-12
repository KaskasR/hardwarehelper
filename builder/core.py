"""Builder: BOM, datasheet facts, wiring, firmware, quote. Pure: no network, no uagents.

Owner B. Writes only ProjectState.builder (bom, datasheets, wiring, firmware, quote).

BOM, datasheet facts and wiring are built from state.ideator.part_choices plus the parts
library (library/modules/*.yaml) and the board file (library/boards/arduino_uno.yaml),
see builder/bom.py and builder/wiring.py; firmware is generated from the same design plus
the modules' firmware snippets (builder/firmware.py). With no part choices it falls back
to the canned fixture data and sketch. Nothing is compiled here.
Network lookups (LCSC price/stock, datasheets, gists) and the arduino-cli compile
(builder/compile.py) live in separate modules called from agent.py, not here. File reads are fine.
"""

from __future__ import annotations

from typing import Any

from builder import retry
from builder.bom import build_bom, build_datasheets, parts
from builder.firmware import generate_firmware
from builder.wiring import assign_wiring
from library.schema import load_all, load_board
from shared.fixtures import DEFAULT_FIXTURE, load_json, load_sketch
from shared.schemas import (
    BomLine,
    DatasheetFact,
    Firmware,
    Issue,
    ProjectState,
    Quote,
    WiringRow,
)

TEAM = "builder"


def make_quote(bom: list[BomLine]) -> Quote:
    """Sum PCB-side prices; any line without a price is listed in missing_prices."""
    missing = [b.ref for b in bom if b.pcb.unit_price_usd is None]
    total = None if missing else sum(b.qty * (b.pcb.unit_price_usd or 0.0) for b in bom)
    if any(b.source == "FIXTURE" for b in bom):
        source = "FIXTURE"
    elif bom and all(b.source == "LIVE" for b in bom):
        source = "LIVE"
    else:
        source = "LIBRARY"
    notes = "Some prices unknown (no LCSC data)." if missing else ""
    return Quote(pcb_parts_total_usd=total, missing_prices=missing, notes=notes, source=source)


def _fixture_firmware(fid: str) -> Firmware:
    sketch_name, sketch = load_sketch(fid)
    return Firmware(
        sketch_name=sketch_name,
        sketch=sketch,
        libraries=load_json(fid, "firmware.json")["libraries"],
        compile_status="not_run",  # filled in by builder/compile.py
        source="FIXTURE",
    )


def run(state: ProjectState, feedback: list[Issue]) -> dict[str, Any]:
    """Return updates for the builder section.

    On a retry, `feedback` holds the Reviewer's errors for the Builder and
    `state.builder` the rejected attempt; builder/retry.py turns them into changes
    (move conflicting pins, drop firmware snippets that broke the compile).
    """
    fid = state.fixture_id or DEFAULT_FIXTURE
    choices = state.ideator.part_choices
    if choices:
        modules = load_all()
        board = load_board()
        bom = build_bom(choices, modules, board)
        datasheets = build_datasheets(bom, choices, modules)
        wiring = retry.reassign_pins(assign_wiring(bom, choices, modules, board), feedback, board)
        spec = state.questioner.spec
        threshold = spec.threshold if spec else None
        previous = state.builder.firmware
        drop = retry.snippets_to_drop(feedback, previous, parts(bom, choices, modules))
        fw_modules = retry.without_snippets(modules, drop)
        firmware = retry.mark_dropped(
            generate_firmware(bom, wiring, choices, fw_modules, threshold=threshold), drop
        )
    else:
        bom_data = load_json(fid, "bom.json")
        bom = [BomLine.model_validate(b) for b in bom_data["bom"]]
        datasheets = [DatasheetFact.model_validate(d) for d in bom_data["datasheets"]]
        wiring = [WiringRow.model_validate(w) for w in load_json(fid, "wiring.json")["wiring"]]
        firmware = _fixture_firmware(fid)
    return {
        "bom": bom,
        "datasheets": datasheets,
        "wiring": wiring,
        "firmware": firmware,
        "quote": make_quote(bom),
    }
