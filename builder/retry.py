"""React to Reviewer errors when the Builder is retried. Pure: no network, no subprocess.

Owner B. builder/core.py's run() is deterministic, so without this a retry rebuilds the
exact design the Reviewer just rejected. The Reviewer's error checks (reviewer/checks.py)
map to these changes:

- firmware_valid (the sketch failed to compile, or has no setup()/loop()) and
  sketch_matches_wiring (a sketch pin constant no wiring row uses) -> drop the firmware
  snippet of the module(s) to blame; their pins stay wired and the sketch says which
  snippets were dropped. Blame comes from the compiler output (C++ names start with the
  part's lower-case ref, e.g. `u3_sht31`; missing headers name a module's include; error
  line numbers point at a line of the sketch) or from the pin constant's name.
  Each dropped snippet is recorded in the sketch (DROP_MARKER), so the next retry keeps
  them dropped. If nothing new can be blamed, every snippet is dropped: a sketch with
  only pin constants and Serial setup still compiles.
- wiring_valid "Pin X is used twice" and pins_capable -> move the offending
  digital/analog/pwm/onewire wires to a free pin that can carry them (then the firmware
  is generated from the new wiring, so pin constants follow).

Other builder errors (parts_powered, module_pins_wired, a wire to a part not in the BOM)
come from the parts library, not from a choice the Builder can redo: they are left alone
and the pipeline gives up after its retries, as before.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from library.schema import Board, Module
from shared.schemas import BomLine, Firmware, Issue, WiringRow

DROP_MARKER = "// Builder retry: dropped the firmware snippet for "
_DROPPED = re.compile(r"^" + re.escape(DROP_MARKER) + r"(\S+)", re.MULTILINE)
_SKETCH_LINE = re.compile(r"\.ino:(\d+):(?:\d+:)?\s*(?:fatal )?error", re.IGNORECASE)
_HEADER = re.compile(r"([\w./-]+\.h)\b")
_PIN_NAME = re.compile(r"Sketch sets (\w+) =")
FIRMWARE_CHECKS = {"firmware_valid", "sketch_matches_wiring"}
MOVABLE = {"digital", "analog", "pwm", "onewire"}  # one board pin per wire, any free pin


# ---------------------------------------------------------------- firmware snippets


def obj_name(ref: str) -> str:
    """C++ name prefix the firmware generator uses for a part (builder/firmware.py)."""
    return re.sub(r"[^a-z0-9_]", "_", ref.lower())


def dropped_before(previous: Firmware | None) -> set[str]:
    """Module ids whose snippets an earlier retry dropped (recorded in the sketch)."""
    return set(_DROPPED.findall(previous.sketch)) if previous else set()


def _snippet_text(module: Module) -> str:
    fw = module.firmware
    if fw is None:
        return ""
    fields = [fw.globals, fw.setup, fw.show_begin, fw.show, fw.show_end, fw.alarm_on]
    fields += [fw.alarm_off, *fw.includes, *(r.expr for r in fw.readings)]
    return "\n".join(fields)


def _error_text(feedback: list[Issue], previous: Firmware | None) -> str:
    """Compiler error lines plus the sketch lines they point at."""
    text = "\n".join(i.message for i in feedback if i.check == "firmware_valid")
    if previous is not None:
        text += "\n" + previous.compiler_output
        sketch = previous.sketch.splitlines()
        for m in _SKETCH_LINE.finditer(text):
            n = int(m.group(1))
            if 1 <= n <= len(sketch):
                text += "\n" + sketch[n - 1]
    return text


def blame(
    feedback: list[Issue], previous: Firmware | None, parts: list[tuple[BomLine, Module]]
) -> set[str]:
    """Module ids whose snippets the feedback points at (only modules that have one)."""
    with_fw = [(line, m) for line, m in parts if m.firmware is not None]
    blamed: set[str] = set()

    errors = _error_text(feedback, previous)
    headers = set(_HEADER.findall(errors))
    for line, m in with_fw:
        if re.search(rf"\b{re.escape(obj_name(line.ref))}_\w", errors):
            blamed.add(m.id)
        if headers & set(m.firmware.includes) - {"Wire.h", "SPI.h"}:
            blamed.add(m.id)

    for issue in feedback:
        if issue.check != "sketch_matches_wiring":
            continue
        name = _PIN_NAME.search(issue.message)
        for _, m in with_fw:
            if name and re.search(rf"\b{re.escape(name.group(1))}\b", _snippet_text(m)):
                blamed.add(m.id)
    return blamed


def snippets_to_drop(
    feedback: list[Issue], previous: Firmware | None, parts: list[tuple[BomLine, Module]]
) -> dict[str, str]:
    """module id -> why its snippet is dropped.

    Without feedback this is a fresh build: nothing is dropped, even if `previous` (an
    older run's firmware) has DROP_MARKERs."""
    if not feedback:
        return {}
    before = dropped_before(previous)
    drop = {mid: "dropped on an earlier retry" for mid in before}
    if not any(i.check in FIRMWARE_CHECKS for i in feedback):
        return drop
    new = blame(feedback, previous, parts) - before
    if new:
        drop.update({mid: "named in the Reviewer's firmware error" for mid in sorted(new)})
    else:
        for _, m in parts:
            if m.firmware is not None and m.id not in drop:
                drop[m.id] = "firmware error with no part to blame, so every snippet is dropped"
    return drop


def without_snippets(modules: dict[str, Module], drop: Iterable[str]) -> dict[str, Module]:
    """Copy of `modules` where the given modules have no firmware snippet."""
    out = dict(modules)
    for mid in drop:
        if mid in out:
            out[mid] = out[mid].model_copy(update={"firmware": None})
    return out


def mark_dropped(firmware: Firmware, drop: dict[str, str]) -> Firmware:
    """Put one DROP_MARKER line per dropped snippet at the top of the sketch."""
    if not drop:
        return firmware
    lines = [f"{DROP_MARKER}{mid} ({why}); its pins stay wired." for mid, why in drop.items()]
    lines.append("// Add the code for those parts by hand.")
    return firmware.model_copy(update={"sketch": "\n".join([*lines, firmware.sketch])})


# ---------------------------------------------------------------- pin reassignment


def _bad_pins(feedback: list[Issue]) -> tuple[set[str], set[str]]:
    """(pins used twice, pins carrying a signal they can't) from the Reviewer's errors."""
    twice = {
        i.ref
        for i in feedback
        if i.check == "wiring_valid" and i.ref and "is used twice" in i.message
    }
    incapable = {i.ref for i in feedback if i.check == "pins_capable" and i.ref}
    return twice, incapable


def _capable(signal: str, board: Board, uses_i2c: bool) -> list[str]:
    pins = board.pins
    if signal == "analog":
        reserved = {pins.i2c_sda, pins.i2c_scl} if uses_i2c else set()
        return [p for p in pins.analog if p not in reserved]
    if signal == "pwm":
        return list(pins.pwm)
    return [p for p in pins.digital if p not in pins.serial]  # digital, onewire


def reassign_pins(wiring: list[WiringRow], feedback: list[Issue], board: Board) -> list[WiringRow]:
    """Move wires off pins the Reviewer rejected, to free pins that can carry them.

    "Used twice": the first net on the pin stays, every other net moves. pins_capable:
    each movable wire on that pin that its signal can't use moves. Only digital, analog,
    pwm and onewire wires move (bus pins are fixed). A wire with no free capable pin is
    left where it is. Returns a new list; rows keep their order.
    """
    twice, incapable = _bad_pins(feedback)
    if not twice and not incapable:
        return wiring
    used = {w.board_pin for w in wiring}
    uses_i2c = any(w.signal in ("i2c_sda", "i2c_scl") for w in wiring)
    rows = list(wiring)
    moved: dict[tuple[str, str], str] = {}  # (old pin, net) -> new pin

    def target(w: WiringRow) -> str | None:
        key = (w.board_pin, w.net)
        if key not in moved:
            free = [p for p in _capable(w.signal, board, uses_i2c) if p not in used]
            if not free:
                return None
            moved[key] = free[0]
            used.add(free[0])
        return moved[key]

    for i, w in enumerate(rows):
        if w.signal not in MOVABLE:
            continue
        move = False
        if w.board_pin in twice:
            first_net = next(r.net for r in wiring if r.board_pin == w.board_pin)
            move = w.net != first_net
        if w.board_pin in incapable:
            move = move or w.board_pin not in _capable(w.signal, board, uses_i2c)
        if move and (new := target(w)):
            rows[i] = w.model_copy(update={"board_pin": new})
    return rows
