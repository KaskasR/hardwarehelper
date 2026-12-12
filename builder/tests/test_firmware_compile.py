import shutil

import pytest

from builder import core
from builder.bom import build_bom
from builder.compile import compile_firmware
from builder.firmware import generate_firmware
from builder.wiring import assign_wiring
from library.schema import load_all, load_board
from shared.fixtures import FIXTURE_IDS, load_json
from shared.schemas import IdeatorSection, PartChoice, ProjectState, Threshold, apply_result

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


def test_plant_alarm_with_spec_threshold_compiles():
    choices = [
        PartChoice.model_validate(c)
        for c in load_json("plant_alarm", "part_choices.json")["part_choices"]
    ]
    modules, board = load_all(), load_board()
    bom = build_bom(choices, modules, board)
    wiring = assign_wiring(bom, choices, modules, board)
    thr = Threshold(value=612, unit="raw", direction="above")
    fw = generate_firmware(bom, wiring, choices, modules, threshold=thr)
    result = compile_firmware(fw)
    assert result.compile_status == "ok", result.compiler_output
