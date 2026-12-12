import pytest
from pydantic import ValidationError

from shared.fixtures import FIXTURE_IDS, load_json, load_sketch
from shared.schemas import (
    Assumption,
    BomLine,
    DatasheetFact,
    FeatureIdea,
    Issue,
    OwnershipError,
    PartChoice,
    PcbPart,
    ProjectState,
    Spec,
    WiringRow,
    apply_result,
    section_fields,
)


def _state() -> ProjectState:
    return ProjectState(project_id="p1", prompt="test")


@pytest.mark.parametrize("fid", FIXTURE_IDS)
def test_fixtures_validate(fid):
    spec = load_json(fid, "spec.json")
    Spec.model_validate(spec["spec"])
    [Assumption.model_validate(a) for a in spec["assumptions"]]
    parts = load_json(fid, "part_choices.json")
    [PartChoice.model_validate(p) for p in parts["part_choices"]]
    [FeatureIdea.model_validate(f) for f in parts["feature_ideas"]]
    bom = load_json(fid, "bom.json")
    [BomLine.model_validate(b) for b in bom["bom"]]
    [DatasheetFact.model_validate(d) for d in bom["datasheets"]]
    [WiringRow.model_validate(w) for w in load_json(fid, "wiring.json")["wiring"]]
    name, sketch = load_sketch(fid)
    assert name == "sketch" and "void setup(" in sketch


@pytest.mark.parametrize("fid", FIXTURE_IDS)
def test_fixtures_invent_nothing(fid):
    """No real-world numbers in fixtures: LCSC is C_TODO, prices/stock/datasheet values null."""
    for b in load_json(fid, "bom.json")["bom"]:
        assert b["source"] == "FIXTURE"
        assert b["pcb"]["lcsc"] == "C_TODO"
        assert b["pcb"]["unit_price_usd"] is None and b["pcb"]["stock"] is None
    for d in load_json(fid, "bom.json")["datasheets"]:
        assert d["value"] is None and d["page"] is None


def test_lcsc_pattern():
    PcbPart(chip="x", lcsc="C12345")
    PcbPart(chip="x", lcsc="C_TODO")
    with pytest.raises(ValidationError):
        PcbPart(chip="x", lcsc="12345")


def test_extra_fields_rejected():
    with pytest.raises(ValidationError):
        Issue(check="c", team="builder", message="m", oops=1)


def test_apply_result_writes_own_section():
    spec = Spec(summary="s", power="USB", source="FIXTURE")
    state = _state()
    new = apply_result(state, "questioner", {"spec": spec})
    assert new.questioner.spec == spec
    assert state.questioner.spec is None  # input not mutated


def test_apply_result_validates_dicts():
    new = apply_result(
        _state(), "reviewer", {"issues": [{"check": "c", "team": "builder", "message": "m"}]}
    )
    assert new.reviewer.issues[0].team == "builder"
    with pytest.raises(ValidationError):
        apply_result(_state(), "reviewer", {"issues": [{"check": "c"}]})


@pytest.mark.parametrize(
    "team,field",
    [
        ("questioner", "bom"),
        ("ideator", "spec"),
        ("builder", "issues"),
        ("reviewer", "wiring"),
        ("builder", "project_id"),
    ],
)
def test_apply_result_rejects_foreign_section(team, field):
    with pytest.raises(OwnershipError):
        apply_result(_state(), team, {field: []})


@pytest.mark.parametrize("team", ["concierge", "nobody"])
def test_apply_result_rejects_non_owner(team):
    with pytest.raises(OwnershipError):
        apply_result(_state(), team, {})


def test_section_fields():
    assert section_fields("questioner") == {"spec", "assumptions", "choices"}
    assert section_fields("ideator") == {"part_choices", "feature_ideas", "uncovered"}
    assert section_fields("builder") == {"bom", "datasheets", "wiring", "firmware", "quote"}
    assert section_fields("reviewer") == {"issues"}


def test_state_roundtrip_json():
    state = apply_result(
        _state(), "questioner", {"spec": Spec(summary="s", power="USB", source="FIXTURE")}
    )
    assert ProjectState.model_validate_json(state.model_dump_json()) == state


def test_question_choices():
    from shared.schemas import QuestionChoices

    c = QuestionChoices(question="Indoor?", options=["Indoors", "Outdoors"])
    state = apply_result(_state(), "questioner", {"choices": [c]})
    assert state.questioner.choices == [c]
    for bad in (["only one"], ["a", "b", "c", "d", "e"]):
        with pytest.raises(ValidationError):
            QuestionChoices(question="q", options=bad)


def test_old_state_without_choices_still_loads():
    old = {"project_id": "p", "prompt": "x", "questioner": {"spec": None, "assumptions": []}}
    assert ProjectState.model_validate(old).questioner.choices == []


def test_ideator_uncovered():
    state = apply_result(_state(), "ideator", {"uncovered": ["soil moisture sensor"]})
    assert state.ideator.uncovered == ["soil moisture sensor"]
    assert ProjectState.model_validate_json(state.model_dump_json()) == state


def test_old_state_without_uncovered_still_loads():
    old = {"project_id": "p", "prompt": "x", "ideator": {"part_choices": [], "feature_ideas": []}}
    assert ProjectState.model_validate(old).ideator.uncovered == []
