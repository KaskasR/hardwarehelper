# Compile sweep: accept a real pin shortage on the all-modules design
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/sweep-all-modules-fix

**Changed:** `builder/tests/test_design_sweep.py` `test_design_compiles` (only runs with
`SWEEP=1`): with 17 library modules, the "every module at once" design needs more analog pins
than the Uno has. The Reviewer correctly reports "Not enough free Arduino Uno R3 pins …", so
that is now the only error allowed there. The sketch must still compile.
**Broken / known issues:** none. `SWEEP=1 uv run pytest builder/tests/test_design_sweep.py`
passes for all 17 modules (singles, pairs, 30 triples, all-modules; with and without threshold).
**Next:** run the compile sweep after adding modules.
