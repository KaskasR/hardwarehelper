"""Every pair of library modules (two of the same included) builds into a design with no
Reviewer errors, with and without a spec threshold. Picks up new modules automatically.

Always on: all pairs, no compile (fast). With SWEEP=1 (and arduino-cli installed): every
single module, every pair and a sample of triples are also compiled.
"""

import itertools
import os
import random
import shutil

import pytest

from builder import core
from builder.compile import compile_firmware
from library.schema import load_all
from reviewer.core import review
from shared.schemas import PartChoice, ProjectState, Spec, Threshold, apply_result

MODULES = load_all()
IDS = sorted(MODULES)
PAIRS = list(itertools.combinations_with_replacement(IDS, 2))
SWEEP = os.environ.get("SWEEP") == "1"


def _threshold(design: tuple[str, ...]) -> Threshold:
    """A threshold in the unit of the design's first reading that has one."""
    for mid in design:
        fw = MODULES[mid].firmware
        for r in fw.readings if fw else []:
            if r.unit:
                return Threshold(value=30, unit=r.unit, direction="above", reading=r.name)
    return Threshold(value=1, unit="raw", direction="below")


def _built(design: tuple[str, ...], with_threshold: bool, same_role: bool = False):
    spec = Spec(
        summary="sweep",
        power="USB 5V",
        threshold=_threshold(design) if with_threshold else None,
        source="LLM",
    )
    choices = [
        PartChoice(
            role="part" if same_role else f"{MODULES[mid].category} {i}",
            module_id=mid,
            name=MODULES[mid].name,
            reason="sweep",
            source="LLM",
        )
        for i, mid in enumerate(design)
    ]
    state = ProjectState(project_id="p", prompt="sweep")
    state = apply_result(state, "questioner", {"spec": spec})
    state = apply_result(state, "ideator", {"part_choices": choices})
    return apply_result(state, core.TEAM, core.run(state, []))


def _errors(state: ProjectState) -> list[str]:
    return [f"{i.check}: {i.message}" for i in review("builder", state) if i.severity == "error"]


@pytest.mark.parametrize("design", PAIRS, ids="+".join)
def test_pair_has_no_reviewer_errors(design):
    for with_threshold in (False, True):
        state = _built(design, with_threshold)
        assert state.builder.firmware.source == "LIBRARY"
        assert not _errors(state), (design, with_threshold)
    # Same role for both parts (e.g. two "indicator" LEDs): checks still map parts right.
    assert not _errors(_built(design, False, same_role=True))


def _compile_designs() -> list[tuple[str, ...]]:
    triples = list(itertools.combinations_with_replacement(IDS, 3))
    sample = random.Random(0).sample(triples, min(30, len(triples)))
    return [(m,) for m in IDS] + PAIRS + sample + [tuple(IDS)]


@pytest.mark.skipif(not SWEEP, reason="compile sweep: set SWEEP=1")
@pytest.mark.skipif(shutil.which("arduino-cli") is None, reason="needs arduino-cli")
@pytest.mark.parametrize("design", _compile_designs() if SWEEP else [], ids="+".join)
@pytest.mark.parametrize("with_threshold", [False, True])
def test_design_compiles(design, with_threshold):
    state = _built(design, with_threshold)
    fw = compile_firmware(state.builder.firmware)
    assert fw.compile_status == "ok", fw.compiler_output
    compiled = state.model_copy(
        update={"builder": state.builder.model_copy(update={"firmware": fw})}
    )
    # A design that really needs more pins than the Uno has (e.g. every library module at
    # once) still compiles, and its only allowed errors name the pin shortage.
    assert not [e for e in _errors(compiled) if "Not enough free" not in e]
