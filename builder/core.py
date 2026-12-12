"""Builder: BOM, datasheet facts, wiring, firmware, quote. Pure: no network, no uagents.

Owner B. Writes only ProjectState.builder (bom, datasheets, wiring, firmware, quote).
Network lookups (LCSC price/stock, datasheets, gists) will live in separate modules
called from agent.py, not here. The arduino-cli compile lives in builder/compile.py.
"""

from __future__ import annotations

from typing import Any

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
    source = "FIXTURE" if any(b.source == "FIXTURE" for b in bom) else "LIVE"
    notes = "Prices unknown until LCSC lookup is implemented." if missing else ""
    return Quote(pcb_parts_total_usd=total, missing_prices=missing, notes=notes, source=source)


def run(state: ProjectState, feedback: list[Issue]) -> dict[str, Any]:
    """Return updates for the builder section.

    TODO(owner B): build BOM from state.ideator.part_choices + library/, real wiring,
    generated firmware; react to `feedback` on retries.
    """
    fid = state.fixture_id or DEFAULT_FIXTURE
    bom_data = load_json(fid, "bom.json")
    bom = [BomLine.model_validate(b) for b in bom_data["bom"]]
    sketch_name, sketch = load_sketch(fid)
    firmware = Firmware(
        sketch_name=sketch_name,
        sketch=sketch,
        libraries=load_json(fid, "firmware.json")["libraries"],
        compile_status="not_run",  # filled in by builder/compile.py
        source="FIXTURE",
    )
    return {
        "bom": bom,
        "datasheets": [DatasheetFact.model_validate(d) for d in bom_data["datasheets"]],
        "wiring": [WiringRow.model_validate(w) for w in load_json(fid, "wiring.json")["wiring"]],
        "firmware": firmware,
        "quote": make_quote(bom),
    }
