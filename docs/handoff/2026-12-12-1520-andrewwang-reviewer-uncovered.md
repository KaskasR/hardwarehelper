# Reviewer: warn about spec items the library can't cover
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/reviewer-uncovered

**Changed:** `reviewer/checks.py` gains `uncovered_items`: when `ideator.uncovered` is non-empty
it returns one `warning` (team `ideator`, no ref) listing the items in order, duplicates
dropped. Registered in `reviewer/core.py` `CHECKS_AFTER["ideator"]` after the existing checks.
Tests in `reviewer/tests/test_checks.py` (empty, ordered/deduped message, never an error so it
never burns Ideator retries).
**Broken / known issues:** none. It is a warning only; a retry can't add library modules.
**Next:** add library modules for the items users ask for most (Owner B).
