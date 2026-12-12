import pytest

from builder import core
from shared.fixtures import FIXTURE_IDS
from shared.schemas import BomLine, PcbPart, ProjectState, PrototypePart, apply_result


@pytest.mark.parametrize("fid", FIXTURE_IDS)
def test_run_returns_own_section(fid):
    state = ProjectState(project_id="p", prompt="x", fixture_id=fid)
    new = apply_result(state, core.TEAM, core.run(state, []))
    b = new.builder
    assert b.bom and b.wiring and b.firmware and b.quote
    assert b.quote.pcb_parts_total_usd is None  # fixtures have no prices
    assert set(b.quote.missing_prices) == {line.ref for line in b.bom}


def _line(ref, price, qty=1):
    return BomLine(
        ref=ref,
        role="r",
        qty=qty,
        prototype=PrototypePart(breakout_name="b"),
        pcb=PcbPart(chip="c", unit_price_usd=price),
        source="LIVE",
    )


def test_quote_sums_when_all_prices_known():
    q = core.make_quote([_line("U1", 1.5, qty=2), _line("U2", 0.25)])
    assert q.pcb_parts_total_usd == pytest.approx(3.25) and q.missing_prices == []
