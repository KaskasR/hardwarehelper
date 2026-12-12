import pytest

from builder import core
from shared.fixtures import FIXTURE_IDS, load_json
from shared.schemas import (
    BomLine,
    IdeatorSection,
    PartChoice,
    PcbPart,
    ProjectState,
    PrototypePart,
    apply_result,
)


@pytest.mark.parametrize("fid", FIXTURE_IDS)
def test_run_builds_from_part_choices(fid):
    choices = [
        PartChoice.model_validate(c) for c in load_json(fid, "part_choices.json")["part_choices"]
    ]
    state = ProjectState(
        project_id="p", prompt="x", fixture_id=fid, ideator=IdeatorSection(part_choices=choices)
    )
    b = apply_result(state, core.TEAM, core.run(state, [])).builder
    assert len(b.bom) == 1 + len(choices)
    assert all(x.source == "LIBRARY" for x in [*b.bom, *b.datasheets, *b.wiring])
    assert b.firmware.source == "FIXTURE" and b.firmware.compile_status == "not_run"
    assert b.quote.pcb_parts_total_usd is None
    assert set(b.quote.missing_prices) == {line.ref for line in b.bom}
    assert b.quote.source == "LIBRARY"


def _line(ref, source, price=None):
    return BomLine(
        ref=ref,
        role="r",
        qty=1,
        prototype=PrototypePart(breakout_name="b"),
        pcb=PcbPart(chip="c", unit_price_usd=price),
        source=source,
    )


def test_quote_source_library_when_not_all_live():
    assert core.make_quote([_line("U1", "LIBRARY"), _line("U2", "LIBRARY")]).source == "LIBRARY"
    assert core.make_quote([_line("U1", "LIVE", 1.0), _line("U2", "LIBRARY")]).source == "LIBRARY"


def test_quote_source_live_and_fixture():
    assert core.make_quote([_line("U1", "LIVE", 1.0), _line("U2", "LIVE", 2.0)]).source == "LIVE"
    assert core.make_quote([_line("U1", "LIVE", 1.0), _line("U2", "FIXTURE")]).source == "FIXTURE"
