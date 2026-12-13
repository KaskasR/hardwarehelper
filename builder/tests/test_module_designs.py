"""Each basic library module builds into a design the Reviewer accepts, and compiles.

One design per module: the module alone, plus an SHT31 when the module has no readings
(so an actuator has a sensor to trigger it).
"""

import shutil

import pytest

from builder import core
from builder.compile import compile_firmware
from library.schema import load_all
from reviewer.core import CHECKS_AFTER
from shared.schemas import IdeatorSection, PartChoice, ProjectState, apply_result

MODULE_IDS = [
    "relay_module",
    "pir_motion_sensor",
    "push_button",
    "led",
    "photoresistor_module",
    "servo_sg90",
    "ds18b20",
    "hc_sr04_ultrasonic",
    "potentiometer_module",
    "sound_sensor_module",
    "water_level_sensor",
    "vibration_motor_module",
    "tilt_switch_module",
]
MODULES = load_all()


def _choice(module_id: str, role: str) -> PartChoice:
    return PartChoice(
        role=role,
        module_id=module_id,
        name=MODULES[module_id].name,
        reason="test design",
        source="LLM",
    )


def _built(module_id: str) -> ProjectState:
    choices = [_choice(module_id, module_id)]
    fw = MODULES[module_id].firmware
    if fw is None or not fw.readings:
        choices.insert(0, _choice("sht31", "sensor"))
    state = ProjectState(project_id="p", prompt="x", ideator=IdeatorSection(part_choices=choices))
    return apply_result(state, core.TEAM, core.run(state, []))


def _errors(state: ProjectState) -> list[str]:
    return [
        f"{i.check}: {i.message}"
        for check in CHECKS_AFTER["builder"]
        for i in check(state)
        if i.severity == "error"
    ]


@pytest.mark.parametrize("module_id", MODULE_IDS)
def test_module_design_passes_builder_checks(module_id):
    state = _built(module_id)
    assert state.builder.firmware.source == "LIBRARY"
    assert "TODO: no firmware snippet" not in state.builder.firmware.sketch
    assert not _errors(state)


@pytest.mark.skipif(shutil.which("arduino-cli") is None, reason="needs arduino-cli")
@pytest.mark.parametrize("module_id", MODULE_IDS)
def test_module_design_compiles(module_id):
    state = _built(module_id)
    fw = compile_firmware(state.builder.firmware)
    assert fw.compile_status == "ok", fw.compiler_output
    compiled = state.model_copy(
        update={"builder": state.builder.model_copy(update={"firmware": fw})}
    )
    assert not _errors(compiled)
