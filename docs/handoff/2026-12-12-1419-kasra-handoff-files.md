# Handoff notes move to one file per PR
2026-12-12 · KaskasR (with Claude Code) · kasra/handoff-files

**Changed:** New `docs/handoff/` folder: each PR adds its own note file instead of inserting
at the top of `docs/handoff.md`, and PRs no longer edit `CHANGELOG.md` (written at release
time). Both used to conflict on every pair of PRs. Updated CLAUDE.md rules 1 and 6 and the
PR template. `docs/handoff.md` and `CHANGELOG.md` were left untouched on purpose, so
Andrew's open PRs (#3–#8), which edit them, don't get extra conflicts.
**Broken / known issues:** Open PRs #3–#8 still add entries to `docs/handoff.md` and
`CHANGELOG.md`; they will conflict with each other there (keep both entries when resolving).
**Next:**
- After #3–#8 merge: move the `docs/handoff.md` archive into this folder and write the
  v0.2.0 CHANGELOG entry from `git log`.
- A: multi-turn clarifying questions in the Concierge; Ideator from library/.
