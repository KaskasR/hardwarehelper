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


def test_board_line_comes_first():
    board = load_board()
    bom = build_bom(_choices("temp_oled"), load_all(), board)
    b = bom[0]
    assert b.ref == "U1" and b.role == "microcontroller board" and b.qty == 1
    assert b.prototype.breakout_name == board.breakout.name
    assert b.pcb.chip == board.chip and b.pcb.lcsc == board.lcsc
    assert b.prototype.buy_link is None  # board buy_link is TODO
    assert b.pcb.jlcpcb_class is None


def test_temp_oled_refs_and_fields():
    bom = build_bom(_choices("temp_oled"), load_all(), load_board())
    assert [b.ref for b in bom] == ["U1", "U2", "U3"]
    assert [b.role for b in bom[1:]] == ["display", "temperature sensor"]
    assert bom[1].pcb.chip == "SSD1306" and bom[2].pcb.chip == "SHT31"
    assert all(b.source == "LIBRARY" for b in bom)
    for b in bom:
        assert b.pcb.lcsc == "C_TODO"
        assert b.pcb.unit_price_usd is None and b.pcb.stock is None
        assert b.pcb.jlcpcb_class is None and b.prototype.buy_link is None


def test_plant_alarm_refs_use_prefix_and_keep_todo_chip():
    bom = build_bom(_choices("plant_alarm"), load_all(), load_board())
    assert [b.ref for b in bom] == ["U1", "U2", "BZ1"]
    assert bom[1].pcb.chip == "TODO"  # literal: unknown chip stays visible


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


def test_datasheets_map_todo_to_none_and_skip_board():
    modules = load_all()
    choices = _choices("temp_oled")
    bom = build_bom(choices, modules, load_board())
    facts = build_datasheets(bom, choices, modules)
    assert facts and "U1" not in {f.ref for f in facts}
    n = len(modules["ssd1306_oled"].key_specs) + len(modules["sht31"].key_specs)
    assert len(facts) == n
    for f in facts:
        assert f.value is None and f.page is None and f.datasheet_path is None
        assert f.source == "LIBRARY"
    assert any(f.ref == "U2" and f.key == "supply_voltage_range" and f.unit == "V" for f in facts)


def test_datasheets_keep_cited_values():
    base = load_all()["sht31"].model_dump()
    base["id"] = "synthetic"
    base["key_specs"] = [{"name": "x", "value": 3.3, "unit": "V", "page": 4}]
    base["datasheet"] = {"path": "library/datasheets/x.pdf", "url": "TODO"}
    modules = {"synthetic": Module.model_validate(base)}
    choices = [_choice("synthetic")]
    bom = build_bom(choices, modules, load_board())
    (fact,) = build_datasheets(bom, choices, modules)
    assert fact.value == "3.3" and fact.page == 4 and fact.unit == "V"
    assert fact.datasheet_path == "library/datasheets/x.pdf"
