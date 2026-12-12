"""Real LCSC numbers and JLCPCB classes must cite the page they came from (see README)."""

import re
from collections import defaultdict

import pytest

from library.schema import MODULES_DIR

PATHS = sorted([*MODULES_DIR.glob("*.yaml"), *(MODULES_DIR.parent / "boards").glob("*.yaml")])
LCSC_RE = re.compile(r"^\s*lcsc:\s*(C\d+)\b")
CLASS_RE = re.compile(r"^\s*jlcpcb_class:\s*(basic|extended)\b")


def uncited(text: str) -> list[str]:
    """Return the values on lcsc/jlcpcb_class lines that lack a source-URL comment."""
    bad = []
    for line in text.splitlines():
        comment = line.split("#", 1)[1] if "#" in line else ""
        if (m := LCSC_RE.match(line)) and not re.search(r"lcsc\.com|jlcpcb\.com", comment):
            bad.append(m.group(1))
        if (m := CLASS_RE.match(line)) and "jlcpcb.com" not in comment:
            bad.append(f"jlcpcb_class: {m.group(1)}")
    return bad


def test_uncited_helper():
    good = "lcsc: C12345  # X (Y, QFN); https://www.lcsc.com/product-detail/C12345.html, checked D"
    assert uncited(good) == []
    assert uncited("lcsc: C12345\njlcpcb_class: basic  # trust me") == [
        "C12345",
        "jlcpcb_class: basic",
    ]
    assert uncited("lcsc: C_TODO\njlcpcb_class: TODO") == []


@pytest.mark.parametrize("path", PATHS, ids=lambda p: p.stem)
def test_lcsc_values_cite_a_page(path):
    bad = uncited(path.read_text())
    assert not bad, f"{path.name}: {bad} need a '# ...; <lcsc.com/jlcpcb.com URL>' comment"


def test_lcsc_numbers_unique_across_files():
    seen = defaultdict(set)
    for path in PATHS:
        for line in path.read_text().splitlines():
            if m := LCSC_RE.match(line):
                seen[m.group(1)].add(path.name)
    dupes = {c: sorted(files) for c, files in seen.items() if len(files) > 1}
    assert not dupes, f"same LCSC number in several files: {dupes}"
