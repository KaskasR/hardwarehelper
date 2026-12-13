import shutil

import pytest

from builder.compile import compile_firmware
from shared.schemas import Firmware

requires_cli = pytest.mark.skipif(
    shutil.which("arduino-cli") is None, reason="arduino-cli not installed"
)

BLINK = """\
void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
}

void loop() {
  digitalWrite(LED_BUILTIN, HIGH);
  delay(500);
  digitalWrite(LED_BUILTIN, LOW);
  delay(500);
}
"""

BROKEN = """\
void setup() {
  pinMode(LED_BUILTIN, OUTPUT)
}

void loop() {
  undeclared_function();
}
"""


def _fw(sketch: str, name: str = "test sketch") -> Firmware:
    return Firmware(sketch_name=name, sketch=sketch, source="FIXTURE")


@requires_cli
def test_minimal_sketch_compiles():
    out = compile_firmware(_fw(BLINK))
    assert out.compile_status == "ok", out.compiler_output
    assert out.compiler_output
    assert out.sketch == BLINK


@requires_cli
def test_broken_sketch_fails():
    out = compile_firmware(_fw(BROKEN))
    assert out.compile_status == "failed"
    assert "error" in out.compiler_output.lower()


def test_missing_cli_is_not_run():
    fw = _fw(BLINK)
    out = compile_firmware(fw, cli="definitely-not-arduino-cli")
    assert out.compile_status == "not_run"
    assert "not found" in out.compiler_output
    assert fw.compile_status == "not_run" and fw.compiler_output == ""


def test_default_timeout_is_below_the_concierge_wait():
    import inspect

    from builder.compile import COMPILE_TIMEOUT_S, compile_firmware

    assert inspect.signature(compile_firmware).parameters["timeout"].default == COMPILE_TIMEOUT_S
    assert COMPILE_TIMEOUT_S < 240  # concierge/remote.py TIMEOUTS["builder"]
