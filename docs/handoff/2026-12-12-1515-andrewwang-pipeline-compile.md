# Pipeline compiles the Builder's firmware
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/pipeline-compile · PR #12

**Changed (co-owned, needs Kasra's review):** `pipeline.py`'s in-process builder stage is
`build_and_compile`: `builder_core.run`, then `builder.compile.compile_firmware`. Every
builder run (retries too) compiles, so a failed compile goes back to the Builder via the
Reviewer, and the CLI shows `compile: ok`. The agent transport (#22/#24) doesn't need it:
`builder/agent.py` already compiles. Two tests in `tests/test_pipeline.py`.
`test_stop_after_and_resume_equal_full_run` now ignores `firmware.compiler_output`: with
uagents/gRPC loaded in the same process, arduino-cli output picks up a timestamped
"FD from fork parent still in poll list" log line, so two compiles never match exactly.
**Broken / known issues:**
- Local pipeline runs take a few seconds longer (arduino-cli). CI's python job has no
  arduino-cli, so there it stays `not_run` (warning) and the compile test skips.
**Next:** B: generated firmware from wiring + library snippets (firmware-gen), LCSC client.
