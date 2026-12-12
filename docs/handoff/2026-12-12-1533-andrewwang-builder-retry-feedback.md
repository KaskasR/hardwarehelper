# Builder reacts to Reviewer errors on retries
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/builder-retry-feedback

**Changed:**
- `builder/retry.py` (new, pure) + `builder/core.py` `run()`: the TODO "react to
  `feedback` on retries" is done. Before, a retry rebuilt the identical design.
  - `firmware_valid` (compile failed / no setup or loop) and `sketch_matches_wiring`:
    drop the firmware snippet of the module(s) to blame. Blame comes from the compiler
    output (part names like `u3_sht31`, a missing header that a module includes, or the
    sketch line an `.ino:N:` error points at) or the pin constant's name. Dropped snippets
    are listed at the top of the sketch (`// Builder retry: dropped the firmware snippet
    for <module> ...`); pins stay wired. The next retry keeps them dropped; if it can't
    blame anyone new it drops every snippet (pin constants + `Serial.begin` still
    compile; checked with arduino-cli on both demos).
  - `wiring_valid` "Pin X is used twice" and `pins_capable`: move the offending
    digital/analog/pwm/onewire wire to a free capable pin (first net on a pin stays),
    before the firmware is generated, so pin constants follow.
  - Other builder errors (parts_powered, module_pins_wired, wire to a ref not in the
    BOM) are library problems a retry can't fix: unchanged, pipeline gives up as before.
  - A first build (empty feedback) ignores markers left in an older run's firmware.
- No fixture-sketch fallback: the canned sketch describes other parts, so it'd be wrong
  for any design but the fixtures.
- Tests: `builder/tests/test_retry_feedback.py` runs `pipeline.run` with a stubbed
  failing compile (synthetic compiler output) and a stubbed clashing `assign_wiring`.

**Broken / known issues:**
- A dropped module's Arduino library stays in `firmware.libraries` (harmless: still pinned).
- On main, `pipeline.py` doesn't compile yet (#12), so locally only the agent path
  (`builder/agent.py` compiles) triggers the compile retries; #12 adds it to the CLI.
- `builder/core.py` `run()` also changes in #38 (firmware threshold): whoever merges
  second keeps both (`threshold=` goes on the `generate_firmware` call here).

**Next:** B: merge #38/#this in either order and resolve the one-line overlap.
