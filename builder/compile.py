"""Compile Builder firmware with arduino-cli. Not pure: runs a subprocess.

Owner B. Called from builder/agent.py after core.run; core.py stays pure.
Libraries are not installed here: scripts/arduino_setup.sh installs the ones pinned in
fixtures/arduino-libs.txt.
"""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

from shared.schemas import Firmware

DEFAULT_FQBN = "arduino:avr:uno"
MAX_OUTPUT_CHARS = 4000
# Below the Concierge's 240 s wait for the Builder (concierge/remote.py TIMEOUTS), so a slow
# compile comes back as "failed" instead of the whole Builder call timing out.
COMPILE_TIMEOUT_S = 200


def _safe_sketch_name(name: str) -> str:
    """Arduino needs folder name == .ino name; keep it to letters, digits and underscores."""
    safe = re.sub(r"[^A-Za-z0-9_]", "_", name).strip("_")
    if not safe or not safe[0].isalpha():
        safe = f"sketch_{safe}".rstrip("_")
    return safe


def _tail(text: str) -> str:
    return text if len(text) <= MAX_OUTPUT_CHARS else "...\n" + text[-MAX_OUTPUT_CHARS:]


def compile_firmware(
    fw: Firmware,
    *,
    fqbn: str = DEFAULT_FQBN,
    cli: str = "arduino-cli",
    timeout: float = COMPILE_TIMEOUT_S,
) -> Firmware:
    """Return a copy of `fw` with compile_status and compiler_output filled in.

    "ok" / "failed" reflect the compile result. If arduino-cli is not installed the status
    stays "not_run" (a Reviewer warning) so the Builder isn't retried for a missing tool.
    """
    name = _safe_sketch_name(fw.sketch_name)
    with tempfile.TemporaryDirectory(prefix="builder-compile-") as tmp:
        sketch_dir = Path(tmp) / name
        sketch_dir.mkdir()
        (sketch_dir / f"{name}.ino").write_text(fw.sketch)
        cmd = [cli, "compile", "--fqbn", fqbn, "--warnings", "default", "--no-color"]
        cmd.append(str(sketch_dir))
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except FileNotFoundError:
            return fw.model_copy(
                update={"compile_status": "not_run", "compiler_output": f"{cli} not found"}
            )
        except subprocess.TimeoutExpired:
            return fw.model_copy(
                update={
                    "compile_status": "failed",
                    "compiler_output": f"{cli} compile timed out after {timeout}s",
                }
            )
    output = _tail((proc.stdout or "") + (proc.stderr or ""))
    status = "ok" if proc.returncode == 0 else "failed"
    return fw.model_copy(update={"compile_status": status, "compiler_output": output})
