"""Read canned demo data from fixtures/. Scaffold only: delete once teams do real work.

Pure file reads, no network, so core.py modules may use it.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"
FIXTURE_IDS = ("temp_oled", "plant_alarm")
DEFAULT_FIXTURE = "temp_oled"


def fixture_dir(fixture_id: str) -> Path:
    if fixture_id not in FIXTURE_IDS:
        raise KeyError(f"unknown fixture {fixture_id!r}; expected one of {FIXTURE_IDS}")
    return FIXTURES_DIR / fixture_id


def load_json(fixture_id: str, filename: str) -> Any:
    return json.loads((fixture_dir(fixture_id) / filename).read_text())


def load_sketch(fixture_id: str) -> tuple[str, str]:
    """Return (sketch_name, .ino text). Sketch folder is fixtures/<id>/sketch/sketch.ino."""
    path = fixture_dir(fixture_id) / "sketch" / "sketch.ino"
    return path.parent.name, path.read_text()


def load_prompt(fixture_id: str) -> str:
    return (fixture_dir(fixture_id) / "prompt.txt").read_text().strip()
