"""Reviewer checks: plain code, no LLM calls, no network. One function per handoff.

Owner B. Each check returns a list of Issues; each Issue names the team that owns the
fix. Severity "error" sends the work back (max 2 retries); "warning" is reported only.
"""

from __future__ import annotations

from collections import defaultdict

from shared.schemas import Issue, ProjectState

# Uno pins that can be shared by many parts on the same net.
SHARED_RAILS = {"5V", "3V3", "3.3V", "VIN", "GND", "AREF", "IOREF"}
# On the Uno R3 the SDA/SCL header pins are the same signals as A4/A5.
PIN_ALIASES = {"SDA": "A4", "SCL": "A5"}
UNO_SIGNAL_PINS = {f"D{i}" for i in range(14)} | {f"A{i}" for i in range(6)}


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

    # TODO: every module_id exists in library/modules/.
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

    # TODO: every part has power and ground; I2C parts on A4/A5; analog signals on A0-A5;
    # TODO: PWM signals on PWM-capable pins; 3.3V parts not driven by 5V logic.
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
                message="Sketch was not compiled in this run.",
            )
        )
    # TODO: pins used in the sketch match the wiring table; every library is pinned.
    return issues
