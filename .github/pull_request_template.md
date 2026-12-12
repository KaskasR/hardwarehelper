## What

<!-- One or two sentences. -->

## Why

<!-- The problem or task this solves. -->

## Folder touched

<!-- Exactly one owner's folders, OR shared/ alone. -->
- [ ] concierge/ · questioner/ · ideator/ (Owner A)
- [ ] builder/ · reviewer/ · library/ (Owner B)
- [ ] shared/ (**nothing else in this PR**, both owners approve)
- [ ] co-owned: pipeline.py · tests/ · fixtures/ · docs/ · scripts/ · deploy/ · .github/

## Tests run

- [ ] `uv run ruff check` and `uv run ruff format --check .`
- [ ] `uv run pytest`
- [ ] `uv run python -m pipeline "temperature display with an OLED"`
- [ ] Sketches compile (`./scripts/compile_fixtures.sh`), if firmware/fixtures/libs changed

## Handoff

- [ ] Added a new note `docs/handoff/YYYY-MM-DD-HHMM-<branch>.md` (what changed, what's broken, what's next)
- [ ] Did **not** edit `CHANGELOG.md` or `docs/handoff.md` (written at release time)
