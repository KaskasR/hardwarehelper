# Handoff notes

One file per PR, so two PRs never edit the same lines (no merge conflicts).

- **Name:** `YYYY-MM-DD-HHMM-<branch-with-dashes>.md`, e.g.
  `2026-12-12-1430-kasra-handoff-files.md`. The timestamp makes `sort` give time order.
- **Read the newest five** at the start of every session:
  `ls docs/handoff/*.md | grep -v README | sort | tail -5`
- **Never edit someone else's note.** If it's wrong, say so in your own note.
- Notes before this folder existed live in `../handoff.md` (archive, newest at its top).

## Template

```markdown
# <short title>
<date> · <name> · <branch> · PR #<n>

**Changed:** what this PR did (files/folders).
**Broken / known issues:** what doesn't work yet, flaky tests, TODOs you added.
**Next:** the most useful next task, and who it's for.
```
