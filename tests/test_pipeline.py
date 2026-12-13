import shutil

import pytest

import pipeline
from builder import core as builder_core
from concierge import core as concierge_core
from ideator import core as ideator_core
from questioner import core as questioner_core
from shared.fixtures import FIXTURE_IDS, load_prompt


@pytest.mark.parametrize("fid", FIXTURE_IDS)
def test_pipeline_runs_end_to_end(fid):
    state = pipeline.run(load_prompt(fid), project_id="test")
    assert state.fixture_id == fid
    assert state.questioner.spec and state.ideator.part_choices
    assert state.builder.bom and state.builder.wiring and state.builder.firmware
    assert all(i.severity == "warning" for i in state.reviewer.issues)
    package = concierge_core.render_package(state)
    for heading in ("## Spec", "## Parts list", "## Wiring", "## Firmware", "## Feature ideas"):
        assert heading in package


def test_cli_prints_package(capsys):
    assert pipeline.main(["temperature display with an OLED"]) == 0
    out = capsys.readouterr().out
    assert "SSD1306" in out and "C_TODO" in out


def test_cli_usage():
    assert pipeline.main([]) == 2


def _flaky_ideator(fail_times: int):
    """Ideator that returns a duplicate I2C address `fail_times` times, then the fixture."""
    calls = {"n": 0, "feedback": []}

    def run(state, feedback):
        calls["n"] += 1
        calls["feedback"].append(feedback)
        updates = ideator_core.run(state, feedback)
        if calls["n"] <= fail_times:
            first = updates["part_choices"][0]
            dup = first.model_copy(update={"name": "clone", "i2c_address": first.i2c_address})
            updates["part_choices"] = [*updates["part_choices"], dup]
        return updates

    return run, calls


def _teams(ideator_fn):
    return (
        ("questioner", questioner_core.run),
        ("ideator", ideator_fn),
        ("builder", builder_core.run),
    )


def test_retry_sends_feedback_to_owner_then_succeeds():
    fn, calls = _flaky_ideator(fail_times=2)
    state = pipeline.run("temperature display with an OLED", teams=_teams(fn))
    assert calls["n"] == 3  # first try + 2 retries
    assert calls["feedback"][0] == []
    assert calls["feedback"][1][0].check == "parts_valid"
    assert state.builder.firmware is not None


def test_gives_up_after_max_retries():
    fn, calls = _flaky_ideator(fail_times=99)
    with pytest.raises(pipeline.PipelineFailed) as exc:
        pipeline.run("temperature display with an OLED", teams=_teams(fn))
    assert calls["n"] == 1 + pipeline.MAX_RETRIES
    assert exc.value.stage == "ideator"


def test_builder_issue_reruns_only_builder():
    """A failure owned by the builder must not re-run earlier teams."""
    counts = {"questioner": 0, "builder": 0}

    def q(state, fb):
        counts["questioner"] += 1
        return questioner_core.run(state, fb)

    def b(state, fb):
        counts["builder"] += 1
        updates = builder_core.run(state, fb)
        if counts["builder"] == 1:
            updates["wiring"] = [
                *updates["wiring"],
                updates["wiring"][2].model_copy(update={"net": "OTHER"}),
            ]
        return updates

    pipeline.run(
        "temperature display with an OLED",
        teams=(("questioner", q), ("ideator", ideator_core.run), ("builder", b)),
    )
    assert counts == {"questioner": 1, "builder": 2}


@pytest.mark.skipif(shutil.which("arduino-cli") is None, reason="arduino-cli not installed")
def test_default_pipeline_compiles_firmware():
    state = pipeline.run("plant moisture alarm with a buzzer", project_id="test")
    assert state.builder.firmware.compile_status == "ok", state.builder.firmware.compiler_output


def test_compile_failure_sends_work_back_to_builder(monkeypatch):
    calls = {"n": 0}

    def failing_compile(fw):
        calls["n"] += 1
        return fw.model_copy(update={"compile_status": "failed", "compiler_output": "boom"})

    monkeypatch.setattr(pipeline, "compile_firmware", failing_compile)
    with pytest.raises(pipeline.PipelineFailed) as exc:
        pipeline.run("temperature display with an OLED")
    assert exc.value.stage == "builder"
    assert calls["n"] == 1 + pipeline.MAX_RETRIES
    assert any(i.check == "firmware_valid" for i in exc.value.issues)


def test_pipeline_uses_llm_spec(monkeypatch):
    """With a (fake) LLM, the questioner stage's spec flows through the whole pipeline."""
    import json

    from questioner import llm as questioner_llm

    reply = json.dumps(
        {
            "summary": "LLM-made spec",
            "power": "USB 5V",
            "inputs": ["temperature sensor"],
            "outputs": ["OLED display"],
            "requirements": [],
            "open_questions": [],
            "assumptions": [],
        }
    )

    def questioner(state, feedback):
        return questioner_llm.run(state, feedback, complete=lambda _messages: reply)

    teams = (
        ("questioner", questioner),
        ("ideator", ideator_core.run),
        ("builder", builder_core.run),
    )
    state = pipeline.run("temperature display with an OLED", teams=teams)
    assert state.questioner.spec.summary == "LLM-made spec"
    assert state.questioner.spec.source == "LLM"


def test_stop_after_and_resume_equal_full_run():
    partial = pipeline.run(
        "temperature display with an OLED", project_id="x", stop_after="questioner"
    )
    assert partial.questioner.spec is not None
    assert partial.ideator.part_choices == [] and partial.builder.bom == []
    resumed = pipeline.resume(partial, start_at="ideator")
    full = pipeline.run("temperature display with an OLED", project_id="x")
    # compiler_output is log text (it can carry timestamped gRPC fork warnings); compare the rest.
    skip = {"reviewer": True, "builder": {"firmware": {"compiler_output"}}}
    assert resumed.model_dump(exclude=skip) == full.model_dump(exclude=skip)
    assert resumed.questioner == partial.questioner


def test_resume_unknown_stage():
    state = pipeline.run("temperature display", stop_after="questioner")
    with pytest.raises(ValueError):
        pipeline.resume(state, start_at="nope")


def test_resume_async_with_custom_transport():
    """The Concierge's remote mode plugs in its own call_team/review; same retry rule."""
    import asyncio

    from reviewer import core as reviewer_core

    calls = []
    fns = {
        "questioner": questioner_core.run,
        "ideator": ideator_core.run,
        "builder": builder_core.run,
    }

    async def call_team(stage, state, feedback):
        calls.append(stage)
        return fns[stage](state, feedback)

    async def review(stage, state):
        return reviewer_core.review(stage, state)

    from concierge import core as concierge_core

    start = concierge_core.new_project("temperature display with an OLED", project_id="t")
    state = asyncio.run(
        pipeline.resume_async(
            start, order=["questioner", "ideator", "builder"], call_team=call_team, review=review
        )
    )
    assert calls == ["questioner", "ideator", "builder"]
    assert state.builder.bom and state.questioner.spec
