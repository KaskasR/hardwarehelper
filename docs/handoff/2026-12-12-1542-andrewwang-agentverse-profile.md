# Agentverse profile text for the Concierge
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/agentverse-profile

**Changed:** new `deploy/agentverse-profile.md` (co-owned folder): paste-ready Agentverse
profile for the Concierge (name/handle options, one-line description, keywords, avatar
brief, a README with example prompts, an excerpt of real pipeline output and how-it-works)
plus names and descriptions for the four team agents. No code changes. Our public
hackathon link is the Concierge in ASI:One, so this profile is our storefront. We
don't need a website.
**Refreshed** against main at 2f00cdf: 11-module library list, live LCSC price/stock only
with a key (`?` otherwise), I2C/SPI/UART/OneWire wiring, full Reviewer check list, Builder
retries, calibration-mode alarms, vague-request follow-ups; excerpt regenerated with
`python -m pipeline`. Compile claims refer to the Builder agent (the CLI pipeline on main
doesn't compile yet, #12).
**Broken / known issues:** the Questioner doesn't fill `spec.threshold` from the prompt yet,
so "beeps above 70%" was dropped from the examples; add it back when it does. The display name typed into Agentverse may be
overwritten by the code name (`concierge-dev-kasra`) on restart.
**Next (Kasra):** you own the running Concierge on Agentverse, so please paste the
profile (README tab, description, keywords, avatar) and check it in a private window.
Optional later: a nicer reply layout in `concierge/core.py` `render_package`
(your folder).
