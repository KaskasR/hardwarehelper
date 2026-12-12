import shutil

import pytest

from builder import core
from builder.compile import compile_firmware
from shared.fixtures import FIXTURE_IDS, load_json
from shared.schemas import IdeatorSection, PartChoice, ProjectState, apply_result

pytestmark = pytest.mark.skipif(shutil.which("arduino-cli") is None, reason="needs arduino-cli")


@pytest.mark.parametrize("fid", FIXTURE_IDS)
def test_generated_firmware_compiles(fid):
    choices = [
        PartChoice.model_validate(c) for c in load_json(fid, "part_choices.json")["part_choices"]
    ]
    state = ProjectState(
        project_id="p", prompt="x", fixture_id=fid, ideator=IdeatorSection(part_choices=choices)
    )
    fw = apply_result(state, core.TEAM, core.run(state, [])).builder.firmware
    assert fw.source == "LIBRARY"
    result = compile_firmware(fw)
    assert result.compile_status == "ok", result.compiler_output
