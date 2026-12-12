import pytest

from questioner import core
from shared.fixtures import FIXTURE_IDS
from shared.schemas import ProjectState, apply_result


@pytest.mark.parametrize("fid", FIXTURE_IDS)
def test_run_returns_own_section(fid):
    state = ProjectState(project_id="p", prompt="x", fixture_id=fid)
    new = apply_result(state, core.TEAM, core.run(state, []))
    assert new.questioner.spec is not None
    assert new.questioner.spec.board == "arduino:avr:uno"
