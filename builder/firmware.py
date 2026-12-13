"""Generate an Arduino Uno sketch from the design: BOM + wiring + part choices + library.

Owner B. Pure: no network, no subprocess. Compiling happens in builder/compile.py.

Each library module may carry a `firmware` snippet block (library/schema.py
FirmwareSnippet, documented in library/README.md). This module stitches them together:
includes (deduped), one pin constant per wired signal pin (digital/analog/pwm/onewire/uart
and SPI cs; see _gets_constant), globals, setup(), and a loop() that reads every sensor,
prints to Serial, draws on any display and, if there is an actuator, drives it from the
spec's threshold (Spec.threshold) or, without a usable one, from an on/off (digitalRead)
reading such as a PIR or button (on while HIGH). Otherwise the sketch runs in calibration
mode instead of using a made-up number: the alarm stays off, readings go to Serial, and
the user sets THRESHOLD by hand (said in Firmware.notes). analogRead/digitalRead readings
are `int` (printed with DEC, never NAN); everything else is `float`.
"""

from __future__ import annotations

import math
import re
import textwrap
from typing import Any, NamedTuple

from builder.bom import BOARD_REF, known_choices
from library.schema import Module, Reading
from shared.schemas import BomLine, Firmware, PartChoice, Threshold, WiringRow

SKETCH_NAME = "circuit"
# Signals whose wiring rows get a `const uint8_t <REF>_<PIN>_PIN`. SPI rows get one only for
# the `cs` pin: mosi/miso/sck sit on the hardware SPI pins, driven by the SPI library.
PIN_SIGNALS = {"digital", "analog", "pwm", "onewire", "uart"}
_PLACEHOLDER = re.compile(r"\{([A-Z][A-Z0-9_]*)\}")  # C++ braces like `{` or `{}` never match
_INDENT = "  "


class FirmwareError(ValueError):
    """The design can't be turned into a sketch (e.g. a placeholder can't be resolved)."""


def pin_key(pin: str) -> str:
    """Module pin name -> placeholder/constant part: upper-case, non-alphanumerics -> _."""
    return re.sub(r"[^A-Z0-9]", "_", pin.upper())


def pin_constant(ref: str, pin: str) -> str:
    """Name of the generated pin constant, e.g. ("BZ1", "I/O") -> BZ1_I_O_PIN.

    Must contain PIN: the Reviewer's sketch_matches_wiring only recognizes such names."""
    return f"{pin_key(ref)}_{pin_key(pin)}_PIN"


def pin_value(board_pin: str) -> str:
    """Board pin as Arduino code: D8 -> 8, A0 -> A0."""
    if re.fullmatch(r"D\d+", board_pin):
        return board_pin[1:]
    if re.fullmatch(r"A\d+", board_pin):
        return board_pin
    raise FirmwareError(f"Board pin {board_pin!r} can't be a pin constant.")


def _gets_constant(module: Module, row: WiringRow) -> bool:
    """Whether this wiring row gets a pin constant (and so a {PIN_<NAME>} placeholder)."""
    if row.signal == "spi":
        return any(p.pin == row.part_pin and p.role == "cs" for p in module.pinout)
    return row.signal in PIN_SIGNALS


def _c_string(text: str) -> str:
    """Escape text for use inside a C string literal."""
    return text.replace("\\", "\\\\").replace('"', '\\"')


def substitute(template: str, values: dict[str, str], where: str) -> str:
    """Replace {NAME} placeholders; raise FirmwareError naming any left unresolved."""

    def repl(m: re.Match[str]) -> str:
        if m.group(1) not in values:
            raise FirmwareError(f"{where}: unresolved placeholder {{{m.group(1)}}}.")
        return values[m.group(1)]

    return _PLACEHOLDER.sub(repl, template)


def _wrap(text: str, width: int = 86) -> list[str]:
    return textwrap.wrap(text, width) or [""]


def _indent(code: str, level: int = 1) -> list[str]:
    return [(_INDENT * level + line) if line.strip() else "" for line in code.splitlines()]


class _Part:
    """One BOM line with its module, part choice and resolved placeholder values."""

    def __init__(self, line: BomLine, module: Module, choice: PartChoice, wiring: list[WiringRow]):
        self.line, self.module, self.choice = line, module, choice
        self.ref = line.ref
        self.obj = re.sub(r"[^a-z0-9_]", "_", line.ref.lower())
        self.pins = [
            (pin_constant(w.part_ref, w.part_pin), pin_value(w.board_pin), w)
            for w in wiring
            if w.part_ref == line.ref and _gets_constant(module, w)
        ]
        wired = {w.part_pin for _, _, w in self.pins}
        # Signal pins the wiring left out (the Uno ran out of pins): no constant, so the
        # snippet can't be used; generate_firmware leaves a TODO for this part instead.
        self.unwired = [
            pin.pin
            for pin in module.pinout
            if (pin.function in PIN_SIGNALS or (pin.function == "spi" and pin.role == "cs"))
            and pin.pin not in wired
        ]
        self.values = {"REF": self.ref, "OBJ": self.obj}
        for const, _, w in self.pins:
            self.values[f"PIN_{pin_key(w.part_pin)}"] = const
        address = choice.i2c_address or (
            module.i2c_addresses[0].value if module.i2c_addresses else None
        )
        if address:
            self.values["I2C_ADDRESS"] = address

    def fill(self, template: str, extra: dict[str, str] | None = None) -> str:
        values = {**self.values, **(extra or {})}
        return substitute(template, values, f"{self.ref} ({self.module.id})")

    def var(self, reading: Reading) -> str:
        return f"{self.obj}_{reading.name}"


def _design_parts(
    bom: list[BomLine],
    wiring: list[WiringRow],
    part_choices: list[PartChoice],
    modules: dict[str, Module],
) -> list[_Part]:
    lines = [b for b in bom if b.ref != BOARD_REF]
    choices = known_choices(part_choices, modules)
    return [
        _Part(line, modules[c.module_id], c, wiring)
        for line, c in zip(lines, choices, strict=False)
    ]


def _libraries(parts: list[_Part]) -> list[str]:
    libs: list[str] = []
    for p in parts:
        lib = p.module.arduino_library
        if lib is None:
            continue
        for entry in [f"{lib.name}@{lib.version}", *lib.depends]:
            if entry not in libs:
                libs.append(entry)
    return libs


def _number(value: float) -> str:
    """Float as a C++ literal (always with a decimal point or exponent)."""
    text = repr(float(value))
    return text if any(c in text for c in ".e") else f"{text}.0"


def is_binary(reading: Reading) -> bool:
    """A 0/1 reading (digitalRead): it drives an alarm by itself, no threshold needed."""
    return reading.expr.strip().startswith("digitalRead(")


def is_integer(reading: Reading) -> bool:
    """analogRead/digitalRead return int: never NAN, printed without decimals."""
    return reading.expr.strip().startswith(("analogRead(", "digitalRead("))


def _ctype(reading: Reading) -> str:
    return "int" if is_integer(reading) else "float"


def _print_format(reading: Reading) -> str:
    """Second argument of print(): DEC for ints (print(int, 0) would print a raw byte)."""
    return "DEC" if is_integer(reading) else str(reading.decimals)


def _unit_matches(threshold: Threshold, reading: Reading) -> bool:
    return threshold.unit.strip().lower() == reading.unit.strip().lower()


class Trigger(NamedTuple):
    """How the actuators are driven: mode "threshold" (spec value), "binary" (a 0/1
    reading, on while 1) or "calibrate" (no usable threshold, alarm off until set)."""

    part: Any  # _Part here; the Reviewer passes its own objects
    reading: Reading
    mode: str
    threshold: Threshold | None
    why: str | None  # why the spec's threshold wasn't used, if one was given


def pick_trigger(sensors: list[tuple[Any, Reading]], threshold: Threshold | None) -> Trigger:
    """Pick the reading that drives the actuators (reviewer/checks.py threshold_missing
    calls this too, so its warning always matches the sketch):

    1. spec.threshold names a reading: that one (a 0/1 reading needs no number).
    2. spec.threshold without a name: the first reading in the threshold's unit.
    3. A usable threshold (unit matches, finite value) -> "threshold" mode.
    4. Otherwise the first 0/1 (digitalRead) reading, if any -> "binary" mode.
    5. Otherwise "calibrate" on the first reading (or the named one)."""
    binary = [(p, r) for p, r in sensors if is_binary(r)]
    first = sensors[0]
    why = None
    if threshold is not None:
        if threshold.reading is not None:
            named = [(p, r) for p, r in sensors if r.name == threshold.reading]
            if not named:
                names = ", ".join(r.name for _, r in sensors)
                why = f"the design has no reading named {threshold.reading!r} (it has: {names})"
            elif is_binary(named[0][1]):
                return Trigger(*named[0], "binary", None, None)
            else:
                first = named[0]
        else:
            in_unit = [
                (p, r) for p, r in sensors if not is_binary(r) and _unit_matches(threshold, r)
            ]
            if in_unit:
                first = in_unit[0]
            elif not binary:
                first = next(((p, r) for p, r in sensors if not is_binary(r)), first)
        if why is None:
            reading = first[1]
            if is_binary(reading) or not _unit_matches(threshold, reading):
                why = (
                    f"its unit ({threshold.unit}) doesn't match what the sketch measures for "
                    f"{reading.label} ({reading.unit or 'on/off'})"
                )
            elif not math.isfinite(threshold.value):
                why = "its value is not a finite number"
            else:
                return Trigger(*first, "threshold", threshold, None)
    if binary:
        return Trigger(*binary[0], "binary", None, why)
    return Trigger(*first, "calibrate", None, why)


def _reindent(lines: list[str], level: int) -> list[str]:
    """Indent code lines by brace depth, starting at `level` (for stitched-together
    display snippets whose `if (...) {` opens in show_begin and closes in show_end)."""
    out: list[str] = []
    depth = 0
    for line in lines:
        code = line.strip()
        if not code:
            continue
        if code.startswith("}"):
            depth = max(depth - 1, 0)
        out.append(_INDENT * (level + depth) + code)
        depth = max(
            depth + code.count("{") - code.count("}") + (1 if code.startswith("}") else 0), 0
        )
    return out


def generate_firmware(
    bom: list[BomLine],
    wiring: list[WiringRow],
    part_choices: list[PartChoice],
    modules: dict[str, Module],
    threshold: Threshold | None = None,
) -> Firmware:
    """Build one sketch for the whole design. Raises FirmwareError on unresolved placeholders
    or duplicate C++ names; modules without a snippet get a TODO comment instead.

    `threshold` (Spec.threshold) sets when the actuators turn on; without a usable one the
    sketch is generated in calibration mode (no number invented) and says so in `notes`."""
    parts = _design_parts(bom, wiring, part_choices, modules)
    snip = [(p, None if p.unwired else p.module.firmware) for p in parts]
    with_fw = [(p, s) for p, s in snip if s is not None]
    sensors = [(p, r) for p, s in with_fw for r in s.readings]
    displays = [(p, s) for p, s in with_fw if s.show]
    actuators = [(p, s) for p, s in with_fw if s.alarm_on or s.alarm_off]
    notes: list[str] = []

    out: list[str] = [
        "// Generated by the Circuit Design Agent Builder from the parts library (Arduino Uno).",
        "// Parts:",
    ]
    out += [f"//   {p.ref}: {p.module.name} [{p.module.id}] ({p.choice.role})" for p in parts]
    for p, s in snip:
        if p.unwired and p.module.firmware is not None:
            pins = ", ".join(p.unwired)
            out.append(f"// TODO: {p.ref} ({p.module.id}) pin(s) {pins} not wired: the Uno has")
            out.append("//   no free pin left for them, so this part has no code here.")
        elif s is None:
            out.append(f"// TODO: no firmware snippet for {p.module.id} ({p.ref}); add one in")
            out.append(f"//   library/modules/{p.module.id}.yaml to drive it from this sketch.")
    out.append("")

    includes: list[str] = []
    for _, s in with_fw:
        for inc in s.includes:
            if inc not in includes:
                includes.append(inc)
    out += [f"#include <{inc}>" for inc in includes]
    if includes:
        out.append("")

    pin_lines = []
    seen_consts: set[str] = set()
    for p in parts:
        for const, value, w in p.pins:
            if const in seen_consts:
                raise FirmwareError(f"Duplicate pin constant {const} ({p.ref} {w.part_pin}).")
            seen_consts.add(const)
            pin_lines.append(f"const uint8_t {const} = {value};  // {w.part_ref} {w.part_pin}")
    if pin_lines:
        out += ["// Pins, from the wiring table.", *pin_lines, ""]

    var_names = [p.var(r) for p, r in sensors]
    dupes = sorted({v for v in var_names if var_names.count(v) > 1})
    if dupes:
        raise FirmwareError(f"Duplicate reading variables: {', '.join(dupes)}.")

    trig: Trigger | None = None
    if actuators and sensors:
        trig = pick_trigger(sensors, threshold)
        act_refs = ", ".join(p.ref for p, _ in actuators)
        plural = len(actuators) > 1
        turn, stay = ("turn", "stay") if plural else ("turns", "stays")
        label = f"{trig.reading.label} ({trig.part.ref})"
        if trig.mode == "threshold":
            use = trig.threshold
            word = "above" if use.direction == "above" else "below"
            out += [
                f"// Alarm threshold from the spec: {act_refs} on while {label} is {word} "
                f"{_number(use.value)} {trig.reading.unit}.",
                f"const float THRESHOLD = {_number(use.value)};",
                "",
            ]
            notes.append(
                f"Alarm: {act_refs} {turn} on while {label} is {word} "
                f"{_number(use.value)} {trig.reading.unit} (threshold from your spec)."
            )
        elif trig.mode == "binary":
            out += [f"// Alarm: {act_refs} on while {label} reads 1 (HIGH).", ""]
            unused = f" The threshold in your spec wasn't used: {trig.why}." if trig.why else ""
            notes.append(
                f"Alarm: {act_refs} {turn} on while {label} reads 1 (HIGH); an on/off "
                f"signal needs no threshold.{unused}"
            )
        else:
            reason = (
                f"The threshold in your spec wasn't used: {trig.why}."
                if trig.why
                else "No alarm level was given."
            )
            out += [
                "// CALIBRATION MODE: no usable alarm threshold, so none is made up here.",
                f"// The alarm ({act_refs}) stays off; {label} is printed",
                "// over Serial (Serial Monitor, 9600 baud).",
            ]
            if trig.reading.calibrate:
                out += [f"// {line}" for line in _wrap(trig.reading.calibrate)]
            out += [
                "// Then uncomment the next line with your value and upload again. The alarm",
                f"// turns on while {trig.reading.label} is above THRESHOLD (flip > to < in loop()",
                "// if you need below).",
                "// #define THRESHOLD <your value>",
                "",
            ]
            how = (
                f" {trig.reading.calibrate}"
                if trig.reading.calibrate
                else " Note the readings in both states and pick a value between them."
            )
            notes.append(
                f"Calibrate first: {reason} The alarm ({act_refs}) {stay} off until you set "
                f"THRESHOLD: open Serial Monitor at 9600 baud and watch {label}.{how} Then "
                "uncomment `#define THRESHOLD` near the top of the sketch, put your value "
                "there and upload again."
            )
    elif actuators:
        out += ["// TODO: no sensor reading to trigger the actuator(s); they stay off.", ""]
        notes.append(
            "Nothing in this design measures anything, so the alarm parts stay off. Add a "
            "sensor to switch them."
        )
    elif threshold is not None:
        notes.append("The spec's threshold wasn't used: the design has no actuator to drive.")

    globals_code = [p.fill(s.globals) for p, s in with_fw if s.globals.strip()]
    for code in globals_code:
        out += code.rstrip("\n").splitlines()
    if globals_code:
        out.append("")

    out += ["void setup() {", f"{_INDENT}Serial.begin(9600);"]
    if trig is not None and trig.mode == "calibrate":
        out += [
            "#ifndef THRESHOLD",
            f'{_INDENT}Serial.println(F("Calibration mode: no THRESHOLD set, alarm off."));',
            "#endif",
        ]
    for p, s in with_fw:
        if s.setup.strip():
            out.append(f"{_INDENT}// {p.ref}")
            out += _indent(p.fill(s.setup))
    out += ["}", "", "void loop() {"]

    for p, r in sensors:
        out.append(f"{_INDENT}{_ctype(r)} {p.var(r)} = {p.fill(r.expr)};")
    for i, (p, r) in enumerate(sensors):
        sep = "" if i == 0 else "  "
        out.append(f'{_INDENT}Serial.print(F("{sep}{_c_string(r.label)}="));')
        out.append(f"{_INDENT}Serial.print({p.var(r)}, {_print_format(r)});")
        if r.unit:
            out.append(f'{_INDENT}Serial.print(F(" {_c_string(r.unit)}"));')
    if sensors:
        out.append(f"{_INDENT}Serial.println();")
    else:
        out.append(f"{_INDENT}// No sensor readings in this design.")

    for dp, ds in displays:
        out.append(f"{_INDENT}// {dp.ref}: show readings")
        block = dp.fill(ds.show_begin).splitlines()
        for sp, r in sensors:
            block += dp.fill(
                ds.show,
                {
                    "LABEL": _c_string(r.label),
                    "VALUE": sp.var(r),
                    "UNIT": _c_string(r.unit),
                    "DECIMALS": _print_format(r),
                },
            ).splitlines()
        block += dp.fill(ds.show_end).splitlines()
        out += _reindent(block, 1)

    if trig is not None:
        var = trig.part.var(trig.reading)
        calibrating = trig.mode == "calibrate"
        if trig.mode == "binary":
            out.append(f"{_INDENT}// Alarm while {trig.reading.label} reads 1 (HIGH).")
            out.append(f"{_INDENT}if ({var} == HIGH) {{")
        else:
            above = trig.threshold is None or trig.threshold.direction == "above"
            op, word = (">", "above") if above else ("<", "below")
            if calibrating:
                out.append("#ifdef THRESHOLD")
            out.append(f"{_INDENT}// Alarm while {trig.reading.label} is {word} THRESHOLD.")
            if not is_integer(trig.reading):
                out.append(f"{_INDENT}// NAN (sensor error) never alarms.")
            out.append(f"{_INDENT}if ({var} {op} THRESHOLD) {{")
        for p, s in actuators:
            out += _indent(p.fill(s.alarm_on), 2)
        out.append(f"{_INDENT}}} else {{")
        for p, s in actuators:
            out += _indent(p.fill(s.alarm_off), 2)
        out.append(f"{_INDENT}}}")
        if calibrating:
            out.append("#else")
            out.append(f"{_INDENT}// Calibration mode: alarm off.")
            for p, s in actuators:
                out += _indent(p.fill(s.alarm_off))
            out.append("#endif")

    out += [f"{_INDENT}delay(1000);", "}", ""]

    return Firmware(
        sketch_name=SKETCH_NAME,
        sketch="\n".join(out),
        libraries=_libraries(parts),
        compile_status="not_run",  # compiled outside core.py (builder/compile.py)
        notes=notes,
        source="LIBRARY",
    )
