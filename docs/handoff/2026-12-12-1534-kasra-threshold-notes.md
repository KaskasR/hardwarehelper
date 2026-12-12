# Questioner fills Spec.threshold; package shows trigger and firmware notes
2026-12-12 · KaskasR (with Claude Code) · kasra/threshold-notes (on top of #33)

**Changed:** Questioner schema/prompt: a strict `threshold` object (`given` flag + value,
unit, direction, reading) → `Spec.threshold` only when the user stated a level; never
invented; asks for it as an open question when it really matters. Concierge renders
"- Trigger: humidity above 70 %RH" in the spec and `Firmware.notes` under
"## Before you upload".
**Verified live:** "beeps above 70%" → humidity above 70 %RH; "heater relay below 18 C" →
temperature below 18 C; "plant moisture alarm" / "temperature display" → None.
**Next:** Builder uses it (#38, Andrew).
