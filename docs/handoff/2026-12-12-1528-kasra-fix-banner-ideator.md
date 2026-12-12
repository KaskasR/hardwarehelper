# Honest demo banner; Ideator never forces a part into the wrong job
2026-12-12 · KaskasR (with Claude Code) · kasra/fix-banner-ideator

**Changed:**
- `concierge/core.py`: the "Demo data" line now appears only when some section really is
  FIXTURE data (`demo_sections()`), and names which. Before, every reply said "Demo data
  (fixture …)" even when spec, parts, wiring and firmware were all real.
- `ideator/core.py` prompt: match the kind of job (a buzzer is not a light), and prefer
  "not covered" over a part that can't do it. Seen before #31 added an LED: "night light"
  got the active buzzer as its light. With #31 it picks photoresistor + LED (3/3 runs).
**Broken / known issues:** the Ideator rule is prompt-only (LLM judgment), not enforced in code.
**Next:** setup.sh + "Run it yourself" README section.
