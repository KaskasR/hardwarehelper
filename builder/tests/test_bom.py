from builder.bom import build_bom, build_datasheets
from library.schema import Module, load_all, load_board
from shared.fixtures import load_json
from shared.schemas import PartChoice


def _choices(fid):
    return [
        PartChoice.model_validate(c) for c in load_json(fid, "part_choices.json")["part_choices"]
    ]


def _choice(module_id, role="r"):
    return PartChoice(role=role, module_id=module_id, name=module_id, reason="test", source="LLM")


def _none_if_todo(v):
    return None if v == "TODO" else v


def _synthetic(mid, key_specs, datasheet_path="TODO"):
    """Module built from an in-test dict, so tests don't depend on real library values."""
    return Module.model_validate(
        {
            "id": mid,
            "name": mid,
            "category": "sensor",
            "breakout": {"name": f"{mid} breakout", "buy_link": "TODO"},
            "chip": "TODO",
            "lcsc": "C_TODO",
            "jlcpcb_class": "TODO",
            "arduino_library": None,
            "interface": "analog",
            "logic_voltage": "TODO",
            "pinout": [{"pin": "OUT", "function": "analog"}],
            "datasheet": {"path": datasheet_path, "url": "TODO"},
            "key_specs": key_specs,
        }
    )


def test_board_line_comes_first():
    board = load_board()
    bom = build_bom(_choices("temp_oled"), load_all(), board)
    b = bom[0]
    assert b.ref == "U1" and b.role == "microcontroller board" and b.qty == 1
    assert b.prototype.breakout_name == board.breakout.name
    assert b.pcb.chip.startswith(board.chip) and b.pcb.lcsc == board.lcsc
    assert "custom PCB" in b.pcb.chip and board.breakout.name in b.pcb.chip
    assert b.prototype.buy_link == _none_if_todo(board.breakout.buy_link)
    assert b.pcb.jlcpcb_class == _none_if_todo(board.jlcpcb_class)


def test_temp_oled_refs_and_fields():
    modules = load_all()
    choices = _choices("temp_oled")
    bom = build_bom(choices, modules, load_board())
    assert [b.ref for b in bom] == ["U1", "U2", "U3"]
    assert [b.role for b in bom[1:]] == ["display", "temperature sensor"]
    assert all(b.source == "LIBRARY" for b in bom)
    for b, c in zip(bom[1:], choices, strict=True):
        m = modules[c.module_id]
        assert b.prototype.breakout_name == m.breakout.name
        assert b.prototype.buy_link == _none_if_todo(m.breakout.buy_link)
        assert b.pcb.chip == m.chip and b.pcb.lcsc == m.lcsc
        assert b.pcb.jlcpcb_class == _none_if_todo(m.jlcpcb_class)
    for b in bom:
        assert b.pcb.unit_price_usd is None and b.pcb.stock is None  # no lookup in core


def test_plant_alarm_refs_use_prefix():
    bom = build_bom(_choices("plant_alarm"), load_all(), load_board())
    assert [b.ref for b in bom] == ["U1", "U2", "BZ1"]


def test_todo_values_stay_literal_or_become_none():
    modules = {"syn": _synthetic("syn", [])}
    bom = build_bom([_choice("syn")], modules, load_board())
    line = bom[1]
    assert line.pcb.chip == "TODO"  # literal: unknown chip stays visible
    assert line.pcb.lcsc == "C_TODO"
    assert line.pcb.jlcpcb_class is None and line.prototype.buy_link is None


def test_prefix_counts_are_per_prefix():
    choices = [_choice("active_buzzer"), _choice("sht31"), _choice("active_buzzer")]
    bom = build_bom(choices, load_all(), load_board())
    assert [b.ref for b in bom] == ["U1", "BZ1", "U2", "BZ2"]


def test_unknown_module_is_skipped():
    choices = [_choice("no_such_module"), _choice("sht31")]
    modules = load_all()
    bom = build_bom(choices, modules, load_board())
    assert [b.ref for b in bom] == ["U1", "U2"]
    facts = build_datasheets(bom, choices, modules)
    assert {f.ref for f in facts} == {"U2"}
    assert {f.key for f in facts} == {s.name for s in modules["sht31"].key_specs}


def test_datasheets_map_todo_to_none_keep_cited_and_skip_board():
    specs = [
        {"name": "todo_spec", "value": "TODO", "unit": "V", "page": None},
        {"name": "cited_spec", "value": "1.65-3.3", "unit": "V", "page": 4},
        {"name": "numeric_spec", "value": 400, "unit": "kHz", "page": 7},
    ]
    modules = {
        "a": _synthetic("a", specs, datasheet_path="library/datasheets/a.pdf"),
        "b": _synthetic("b", specs[:1]),
    }
    choices = [_choice("a"), _choice("b")]
    bom = build_bom(choices, modules, load_board())
    facts = build_datasheets(bom, choices, modules)
    assert "U1" not in {f.ref for f in facts}  # the board has no facts
    assert len(facts) == len(specs) + 1
    assert all(f.source == "LIBRARY" for f in facts)
    by = {(f.ref, f.key): f for f in facts}
    todo = by[("U2", "todo_spec")]
    assert todo.value is None and todo.page is None and todo.unit == "V"
    cited = by[("U2", "cited_spec")]
    assert cited.value == "1.65-3.3" and cited.page == 4 and cited.unit == "V"
    assert by[("U2", "numeric_spec")].value == "400"
    assert cited.datasheet_path == "library/datasheets/a.pdf"
    assert by[("U3", "todo_spec")].datasheet_path is None  # path TODO -> None


def test_real_library_datasheets_follow_key_specs():
    """Structure only: one fact per key_spec, whatever the library values are."""
    modules = load_all()
    choices = _choices("temp_oled")
    bom = build_bom(choices, modules, load_board())
    facts = build_datasheets(bom, choices, modules)
    n = sum(len(modules[c.module_id].key_specs) for c in choices)
    assert len(facts) == n and "U1" not in {f.ref for f in facts}
