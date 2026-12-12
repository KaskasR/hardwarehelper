# Fixes from the 15-prompt quality sweep (Owner A side)
2026-12-12 · KaskasR (with Claude Code) · kasra/sweep-fixes

**Sweep:** 15 prompts end to end + arduino-cli compile, 84 s total; every sketch compiled,
no pin conflicts. Owner A defects fixed here:
- Vague request ("something for my desk") crashed with "did not pass review": the
  Reviewer's spec_complete errors on no inputs/outputs even when the Questioner is waiting
  for answers. `concierge/chat.py` now asks the open questions in that case.
- Ideator: no parts the spec didn't ask for; match by function ("LCD"/"screen" can use the
  OLED); a button is not a joystick. Live: soil logger now uses the OLED; robot car no
  longer gets a button as joystick (motor driver reported uncovered).
- Ideator `uncovered` deduped ignoring case/spacing.
**For Owner B (from the sweep):** `builder/firmware.py` always generates "alarm while the
first reading is above THRESHOLD": night light switches on when bright, thermostat heats
when warm, humidity monitor used temperature; toggle/blink behaviours are lost. #33/#38
cover part of it (threshold + direction). Also consider: `spec_complete` could skip the
"no inputs/outputs" error when open_questions exist (the Concierge now handles it).
**Still open (A):** Questioner sometimes adds unrequested outputs (status LED); fixing in
#40 (same prompt).
