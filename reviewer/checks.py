"""Reviewer checks: plain code, no LLM calls, no network. One function per handoff.

Owner B. Each check returns a list of Issues; each Issue names the team that owns the
fix. Severity "error" sends the work back (max 2 retries); "warning" is reported only.
"""

from __future__ import annotations

import re
from collections import defaultdict
from functools import cache
from pathlib import Path

from builder.firmware import pick_trigger
from library.schema import Board, Module, load_all, load_board
from shared.schemas import BomLine, Issue, PartChoice, ProjectState, WiringRow

BOARD: Board = load_board()

# Board pins that can be shared by many parts on the same net. The board file lists the
# power/ground header labels; the extra names are other Uno header labels we accept.
SHARED_RAILS = {"3.3V", "VIN", "AREF", "IOREF"} | set(BOARD.pins.power) | set(BOARD.pins.ground)
# On the Uno R3 the SDA/SCL header pins are the same signals as A4/A5.
PIN_ALIASES = {"SDA": BOARD.pins.i2c_sda, "SCL": BOARD.pins.i2c_scl}
UNO_SIGNAL_PINS = set(BOARD.pins.digital) | set(BOARD.pins.analog)

# BOM line for the board itself (no wiring rows of its own). Fixtures use U1.
BOARD_REF = "U1"
BOARD_ROLE = "microcontroller board"

LIBS_FILE = Path(__file__).resolve().parents[1] / "fixtures" / "arduino-libs.txt"


@cache
def _modules() -> dict[str, Module]:
    return load_all()


def _pinned_libraries() -> set[str]:
    """'Name@version' lines of fixtures/arduino-libs.txt (comments and blanks skipped)."""
    lines = (line.strip() for line in LIBS_FILE.read_text().splitlines())
    return {line for line in lines if line[:1] not in ("", "#")}


def _is_board(line: BomLine) -> bool:
    return line.ref == BOARD_REF or line.role == BOARD_ROLE


def _choice_for(line: BomLine, state: ProjectState) -> PartChoice | None:
    """The part choice behind a BOM line; None if it can't be told.

    The Builder makes one BOM line per library part choice, in order (builder/bom.py), so
    the n-th non-board line belongs to the n-th known choice when their roles agree. That
    also works when two parts share a role (two LEDs). Otherwise: the one choice with the
    line's role, if exactly one has it."""
    choices = state.ideator.part_choices
    modules = _modules()
    lines = [b for b in state.builder.bom if not _is_board(b)]
    known = [c for c in choices if c.module_id in modules]
    if line in lines:
        i = lines.index(line)
        if i < len(known) and known[i].role == line.role:
            return known[i]
    matches = [c for c in choices if c.role == line.role]
    return matches[0] if len(matches) == 1 else None


def _norm_pin(pin: str) -> str:
    p = pin.strip().upper()
    return PIN_ALIASES.get(p, p)


def spec_complete(state: ProjectState) -> list[Issue]:
    """Questioner -> Ideator handoff."""
    spec = state.questioner.spec
    if spec is None:
        return [Issue(check="spec_complete", team="questioner", message="No spec was produced.")]
    issues: list[Issue] = []
    if not spec.inputs and not spec.outputs:
        issues.append(
            Issue(
                check="spec_complete",
                team="questioner",
                message="Spec lists no inputs and no outputs.",
            )
        )
    if spec.open_questions:
        issues.append(
            Issue(
                check="spec_complete",
                team="questioner",
                severity="warning",
                message=f"{len(spec.open_questions)} open question(s) remain.",
            )
        )
    # TODO: requirements are measurable; power source is compatible with Uno.
    return issues


def parts_valid(state: ProjectState) -> list[Issue]:
    """Ideator -> Builder handoff."""
    choices = state.ideator.part_choices
    if not choices:
        return [Issue(check="parts_valid", team="ideator", message="No parts were chosen.")]
    issues: list[Issue] = []

    by_address: dict[str, list[str]] = defaultdict(list)
    for p in choices:
        if p.i2c_address:
            by_address[p.i2c_address.lower()].append(p.name)
    for addr, names in sorted(by_address.items()):
        if len(names) > 1:
            issues.append(
                Issue(
                    check="parts_valid",
                    team="ideator",
                    ref=addr,
                    message=f"Duplicate I2C address {addr}: {', '.join(names)}.",
                )
            )

    # every module_id exists in library/modules/: see parts_in_library.
    # TODO: logic voltage of each module is compatible with the Uno's 5V I/O.
    # TODO: total pin count fits the Uno.
    return issues


def wiring_valid(state: ProjectState) -> list[Issue]:
    """Builder wiring check (before firmware is trusted)."""
    issues: list[Issue] = []
    wiring = state.builder.wiring
    if not wiring:
        return [Issue(check="wiring_valid", team="builder", message="No wiring rows.")]

    known_refs = {b.ref for b in state.builder.bom}
    for w in wiring:
        if w.part_ref not in known_refs:
            issues.append(
                Issue(
                    check="wiring_valid",
                    team="builder",
                    ref=w.part_ref,
                    message=f"Wiring uses {w.part_ref!r}, which is not in the BOM.",
                )
            )

    # A signal pin may carry only one net (several parts on one I2C net is fine).
    nets_by_pin: dict[str, set[str]] = defaultdict(set)
    for w in wiring:
        pin = _norm_pin(w.board_pin)
        if pin in SHARED_RAILS:
            continue
        if pin not in UNO_SIGNAL_PINS:
            issues.append(
                Issue(
                    check="wiring_valid",
                    team="builder",
                    ref=w.board_pin,
                    message=f"{w.board_pin!r} is not an Arduino Uno pin.",
                )
            )
            continue
        nets_by_pin[pin].add(w.net)
    for pin, nets in sorted(nets_by_pin.items()):
        if len(nets) > 1:
            names = ", ".join(sorted(nets))
            issues.append(
                Issue(
                    check="wiring_valid",
                    team="builder",
                    ref=pin,
                    message=f"Pin {pin} is used twice (nets: {names}).",
                )
            )

    for pin in ("D0", "D1"):
        if pin in nets_by_pin:
            issues.append(
                Issue(
                    check="wiring_valid",
                    team="builder",
                    severity="warning",
                    ref=pin,
                    message=f"{pin} is the USB serial line; uploads may fail.",
                )
            )

    # Power/ground: parts_powered. Pin capability: pins_capable.
    # TODO: 3.3V parts not driven by 5V logic (needs cited logic_voltage values).
    return issues


def firmware_valid(state: ProjectState) -> list[Issue]:
    """Builder -> final package handoff."""
    fw = state.builder.firmware
    if fw is None:
        return [Issue(check="firmware_valid", team="builder", message="No firmware produced.")]
    issues: list[Issue] = []
    for fn in ("setup", "loop"):
        if f"void {fn}(" not in fw.sketch:
            issues.append(
                Issue(
                    check="firmware_valid",
                    team="builder",
                    message=f"Sketch has no {fn}() function.",
                )
            )
    if fw.compile_status == "failed":
        issues.append(
            Issue(
                check="firmware_valid",
                team="builder",
                message="Sketch failed to compile.\n" + fw.compiler_output[-500:],
            )
        )
    elif fw.compile_status == "not_run":
        issues.append(
            Issue(
                check="firmware_valid",
                team="builder",
                severity="warning",
                message=(
                    "Sketch was not compiled in this run (needs arduino-cli: "
                    "./scripts/arduino_setup.sh)."
                ),
            )
        )
    # Sketch pins vs wiring: sketch_matches_wiring. Library pins: libraries_pinned.
    return issues


def parts_in_library(state: ProjectState) -> list[Issue]:
    """Ideator -> Builder handoff: every chosen module exists in library/modules/."""
    modules = _modules()
    return [
        Issue(
            check="parts_in_library",
            team="ideator",
            ref=p.module_id,
            message=f"{p.name!r} uses module_id {p.module_id!r}, which is not in the library.",
        )
        for p in state.ideator.part_choices
        if p.module_id not in modules
    ]


def parts_powered(state: ProjectState) -> list[Issue]:
    """Every BOM part (except the board) has a power wire and a ground wire."""
    signals: dict[str, set[str]] = defaultdict(set)
    for w in state.builder.wiring:
        signals[w.part_ref].add(w.signal)
    issues: list[Issue] = []
    for line in state.builder.bom:
        if _is_board(line):
            continue
        missing = [s for s in ("power", "ground") if s not in signals[line.ref]]
        if missing:
            issues.append(
                Issue(
                    check="parts_powered",
                    team="builder",
                    ref=line.ref,
                    message=f"{line.ref} ({line.role}) has no {' or '.join(missing)} wire.",
                )
            )
    return issues


def _spi_role(state: ProjectState, w: WiringRow) -> str:
    """mosi/miso/sck/cs of an spi wiring row: the library module pin's role, else the net."""
    line = next((b for b in state.builder.bom if b.ref == w.part_ref), None)
    choice = _choice_for(line, state) if line else None
    module = _modules().get(choice.module_id) if choice else None
    if module is not None:
        name = w.part_pin.strip().upper()
        for pin in module.pinout:
            if pin.function == "spi" and pin.pin.strip().upper() == name and pin.role:
                return pin.role
    net = w.net.strip().lower()
    return net if net in ("mosi", "miso", "sck") else "cs"


def pins_capable(state: ProjectState) -> list[Issue]:
    """Signals sit on board pins that can carry them (I2C, analog, PWM, SPI, UART, OneWire).

    SPI mosi/miso/sck need the hardware SPI pins; SPI cs, UART and OneWire need a digital
    pin that isn't the USB serial line (D0/D1).
    """
    pins = BOARD.pins
    free_digital = set(pins.digital) - set(pins.serial)
    allowed = {
        "i2c_sda": {pins.i2c_sda},
        "i2c_scl": {pins.i2c_scl},
        "analog": set(pins.analog),
        "pwm": set(pins.pwm),
        "spi mosi": {pins.spi_mosi},
        "spi miso": {pins.spi_miso},
        "spi sck": {pins.spi_sck},
        "spi cs": free_digital,
        "uart": free_digital,
        "onewire": free_digital,
    }
    issues: list[Issue] = []
    for w in state.builder.wiring:
        kind = f"spi {_spi_role(state, w)}" if w.signal == "spi" else w.signal
        ok = allowed.get(kind)
        if ok is None or _norm_pin(w.board_pin) in ok:
            continue
        issues.append(
            Issue(
                check="pins_capable",
                team="builder",
                ref=w.board_pin,
                message=(
                    f"{w.part_ref}.{w.part_pin} is a {kind} signal on {w.board_pin}; "
                    f"{BOARD.name} supports it only on {', '.join(sorted(ok))}."
                ),
            )
        )
    return issues


def module_pins_wired(state: ProjectState) -> list[Issue]:
    """Every library module pin (spi/uart/onewire included) has a wiring row.

    BOM lines are mapped to part choices by role; lines that don't map to exactly one
    part choice with a library module are skipped.
    """
    modules = _modules()
    wired = {(w.part_ref, w.part_pin.strip().upper()) for w in state.builder.wiring}
    used = {_norm_pin(w.board_pin) for w in state.builder.wiring}
    issues: list[Issue] = []
    for line in state.builder.bom:
        choice = _choice_for(line, state)
        module = modules.get(choice.module_id) if choice else None
        if module is None:
            continue
        for pin in module.pinout:
            if (line.ref, pin.pin.strip().upper()) in wired:
                continue
            what = f"{line.ref} ({module.id}) {pin.pin} ({pin.function})"
            if _out_of_pins(pin.function, used):
                message = (
                    f"Not enough free {BOARD.name} pins for {what}: the design needs more "
                    f"{pin.function} pins than the board has. Use fewer parts."
                )
            else:
                message = f"{line.ref} ({module.id}) pin {pin.pin} ({pin.function}) "
                message += "has no wiring row."
            issues.append(
                Issue(check="module_pins_wired", team="builder", ref=line.ref, message=message)
            )
    return issues


def _out_of_pins(function: str, used: set[str]) -> bool:
    """Whether every board pin that could carry `function` is already used."""
    pins = BOARD.pins
    free_digital = set(pins.digital) - set(pins.serial)
    capable = {
        "analog": set(pins.analog),
        "pwm": set(pins.pwm),
        "digital": free_digital,
        "onewire": free_digital,
        "uart": free_digital,
        "spi": free_digital,
    }.get(function)
    return capable is not None and capable <= used


def i2c_address_conflict(state: ProjectState) -> list[Issue]:
    """Warn when two BOM parts end up on the same I2C address (e.g. two SHT31s at 0x44).

    The address is the part choice's i2c_address, else the module's first cited one: the
    same rule builder/firmware.py uses. parts_valid only sees addresses the Ideator set.
    A warning: the Builder can't fix it (the address pins aren't in the library pinout),
    and the rest of the design is still usable.
    """
    modules = _modules()
    by_address: dict[str, list[str]] = defaultdict(list)
    for line in state.builder.bom:
        choice = _choice_for(line, state)
        module = modules.get(choice.module_id) if choice else None
        if module is None:
            continue
        address = choice.i2c_address or (
            module.i2c_addresses[0].value if module.i2c_addresses else None
        )
        if address:
            by_address[address.lower()].append(line.ref)
    return [
        Issue(
            check="i2c_address_conflict",
            team="ideator",
            severity="warning",
            ref=address,
            message=(
                f"{', '.join(refs)} share I2C address {address}, so only one of them "
                "will answer. Use one of them, or set the other to a different address "
                "(see its board's address pin)."
            ),
        )
        for address, refs in sorted(by_address.items())
        if len(refs) > 1
    ]


def libraries_pinned(state: ProjectState) -> list[Issue]:
    """Every firmware library is pinned in fixtures/arduino-libs.txt (CI installs those)."""
    fw = state.builder.firmware
    if fw is None:
        return []
    pinned = _pinned_libraries()
    return [
        Issue(
            check="libraries_pinned",
            team="builder",
            ref=lib,
            message=f"Library {lib!r} is not pinned in fixtures/arduino-libs.txt.",
        )
        for lib in fw.libraries
        if lib not in pinned
    ]


def _logic_voltage_unverified(module: Module) -> bool:
    """TODO, or a cited value that still says part of it is unverified."""
    lv = module.logic_voltage
    return lv == "TODO" or "unverified" in lv.lower()


def logic_voltage_unverified(state: ProjectState) -> list[Issue]:
    """One warning listing chosen modules whose logic voltage is TODO or unverified."""
    modules = _modules()
    todo = sorted(
        {
            p.module_id
            for p in state.ideator.part_choices
            if p.module_id in modules and _logic_voltage_unverified(modules[p.module_id])
        }
    )
    if not todo:
        return []
    return [
        Issue(
            check="logic_voltage_unverified",
            team="builder",
            severity="warning",
            message=(
                f"Logic voltage not verified for: {', '.join(todo)}. "
                f"Check each is safe with {BOARD.name} 5V I/O."
            ),
        )
    ]


# Pin constants in a sketch. Only names containing "PIN" count, so values like
# `SCREEN_WIDTH = 128` or `OLED_ADDRESS = 0x3C` are ignored. Matches:
#   const uint8_t BUZZER_PIN = 8;   const int LED_PIN = A0;   #define BUZZER_PIN 8
# I2C (Wire) pins are not declared this way, so they are ignored automatically.
_PIN_CONST = re.compile(
    r"^\s*(?:const\s+(?:\w+\s+)+?(?P<n1>\w*PIN\w*)\s*=\s*(?P<v1>[Aa]?\d+)\s*;"
    r"|#define\s+(?P<n2>\w*PIN\w*)\s+\(?(?P<v2>[Aa]?\d+)\)?\s*(?://.*)?$)",
    re.MULTILINE,
)


def _sketch_pins(sketch: str) -> list[tuple[str, str]]:
    """(constant name, board pin) pairs; bare numbers become D-pins (8 -> D8)."""
    found = []
    for m in _PIN_CONST.finditer(sketch):
        name = m.group("n1") or m.group("n2")
        value = (m.group("v1") or m.group("v2")).upper()
        found.append((name, value if value.startswith("A") else f"D{value}"))
    return found


def sketch_matches_wiring(state: ProjectState) -> list[Issue]:
    """Flag each sketch pin constant that no wiring row uses.

    Error for generated firmware (builder/firmware.py takes its pin constants from the
    wiring, so a mismatch is a Builder bug a retry should fix). Warning for canned FIXTURE
    sketches, which a retry can't change."""
    fw = state.builder.firmware
    if fw is None:
        return []
    severity = "warning" if fw.source == "FIXTURE" else "error"
    wired = {_norm_pin(w.board_pin) for w in state.builder.wiring}
    return [
        Issue(
            check="sketch_matches_wiring",
            team="builder",
            severity=severity,
            ref=pin,
            message=f"Sketch sets {name} = {pin}, but no wiring row uses {pin}.",
        )
        for name, pin in _sketch_pins(fw.sketch)
        if pin not in wired
    ]


# ---- PCB side of the BOM (LCSC). Warnings only: missing data is not a wiring mistake,
# so it must not burn Builder retries. One warning per check, listing the BOM refs.


def _refs_warning(check: str, refs: list[str], message: str) -> list[Issue]:
    if not refs:
        return []
    return [
        Issue(
            check=check,
            team="builder",
            severity="warning",
            ref=refs[0] if len(refs) == 1 else None,
            message=f"{message}: {', '.join(refs)}.",
        )
    ]


def lcsc_unknown(state: ProjectState) -> list[Issue]:
    """BOM lines whose PCB-side chip has no LCSC part number yet (C_TODO)."""
    refs = [b.ref for b in state.builder.bom if b.pcb.lcsc == "C_TODO"]
    return _refs_warning("lcsc_unknown", refs, "No LCSC part number (C_TODO) for")


def price_missing(state: ProjectState) -> list[Issue]:
    """Lines with an LCSC number but no unit price (C_TODO lines are lcsc_unknown's)."""
    refs = [
        b.ref for b in state.builder.bom if b.pcb.lcsc != "C_TODO" and b.pcb.unit_price_usd is None
    ]
    return _refs_warning("price_missing", refs, "No LCSC price for")


def out_of_stock(state: ProjectState) -> list[Issue]:
    """Lines whose known LCSC stock is below the quantity needed (0 included)."""
    refs = [b.ref for b in state.builder.bom if b.pcb.stock is not None and b.pcb.stock < b.qty]
    return _refs_warning("out_of_stock", refs, "Not enough LCSC stock for")


def uncovered_items(state: ProjectState) -> list[Issue]:
    """One warning listing spec items the parts library can't cover yet.

    Warning only: a retry can't add library modules, so it must not burn Ideator retries.
    """
    items = list(dict.fromkeys(state.ideator.uncovered))
    if not items:
        return []
    return [
        Issue(
            check="uncovered_items",
            team="ideator",
            severity="warning",
            ref=None,
            message=f"The parts library can't cover yet: {', '.join(items)}.",
        )
    ]


def threshold_missing(state: ProjectState) -> list[Issue]:
    """Warn when a sensor drives an actuator but the sketch will start in calibration mode.

    Uses builder/firmware.py's own trigger rule (pick_trigger), so the warning always
    matches the generated sketch: a 0/1 reading (PIR, button) needs no threshold, and a
    threshold counts only if its unit matches the reading. A warning for the Questioner,
    never a retry.
    """
    spec = state.questioner.spec
    modules = _modules()
    chosen = [modules[c.module_id] for c in state.ideator.part_choices if c.module_id in modules]
    fw = [m.firmware for m in chosen if m.firmware is not None]
    sensors = [(None, r) for f in fw for r in f.readings]
    if not sensors or not any(f.alarm_on or f.alarm_off for f in fw):
        return []
    trig = pick_trigger(sensors, spec.threshold if spec else None)
    if trig.mode != "calibrate":
        return []
    reading = trig.reading
    problem = (
        f"the alarm level in the spec wasn't used ({trig.why})"
        if trig.why
        else "no alarm level was given"
    )
    return [
        Issue(
            check="threshold_missing",
            team="questioner",
            severity="warning",
            ref=reading.name,
            message=(
                f"The alarm is driven by {reading.label} ({reading.unit}) but {problem}, so "
                "the sketch starts in calibration mode. The alarm stays off until you set "
                "THRESHOLD: open Serial Monitor at 9600 baud, note the readings in both "
                "states, and set a value between them."
            ),
        )
    ]
