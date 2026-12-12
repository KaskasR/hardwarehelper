# Package shows what the parts library can't cover
2026-12-12 · KaskasR (with Claude Code) · kasra/render-uncovered

**Changed:** `concierge.core.render_package` renders `state.ideator.uncovered` (#17) as
"## Not covered by the parts library yet", after "Why these parts". Absent when empty.
**Broken / known issues:** The Ideator still writes these as a fake last feature idea
until its follow-up PR switches to the real field (Ideator session will do it now).
**Next:** Ideator session: write `uncovered` instead of the fake feature idea.
