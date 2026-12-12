# Agentverse profile text for the Concierge
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/agentverse-profile

**Changed:** new `deploy/agentverse-profile.md` (co-owned folder): paste-ready Agentverse
profile for the Concierge (name/handle options, one-line description, keywords, avatar
brief, a README with example prompts, an excerpt of real pipeline output and how-it-works)
plus names and descriptions for the four team agents. No code changes. Our public
hackathon link is the Concierge in ASI:One, so this profile is our storefront. We
don't need a website.
**Broken / known issues:** the README's "humidity monitor that beeps above 70%" example
only shows a trigger once #33/#38/#40 merge. The display name typed into Agentverse may be
overwritten by the code name (`concierge-dev-kasra`) on restart.
**Next (Kasra):** you own the running Concierge on Agentverse, so please paste the
profile (README tab, description, keywords, avatar) and check it in a private window.
Optional later: a nicer reply layout in `concierge/core.py` `render_package`
(your folder).
