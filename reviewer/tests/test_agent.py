from reviewer.agent import build_agent


def test_agent_builds(monkeypatch):
    """Wiring smoke test: constructs the uAgent without running it (no network)."""
    monkeypatch.setenv("AGENT_ENV", "dev")
    monkeypatch.setenv("DEV_NAME", "pytest")
    monkeypatch.setenv("REVIEWER_SEED", "pytest-only-seed-reviewer")
    agent = build_agent()
    assert agent.name == "reviewer-dev-pytest"
    assert agent.address.startswith("agent1")


def _task(team: str):
    from shared import messages
    from shared.schemas import ProjectState

    return messages.make_task(ProjectState(project_id="p1", prompt="x"), team, [])


def test_review_safely_returns_the_checks_issues():
    import logging

    from reviewer import agent, core
    from shared import messages

    reply = agent.review_safely(_task("questioner"), logging.getLogger("t"))
    assert (reply.project_id, reply.team) == ("p1", "questioner")
    issues = messages.decode_issue(reply)
    assert issues  # an empty state has no spec, so spec_complete reports it
    assert core.errors(issues)


def test_review_safely_fails_closed_when_a_check_raises(monkeypatch, caplog):
    """A crashing review must answer with an error, never pass the stage unchecked."""
    import logging

    from reviewer import agent, core
    from shared import messages

    def boom(stage, state):
        raise KeyError("pin")

    monkeypatch.setattr(agent.core, "review", boom)
    with caplog.at_level(logging.ERROR):
        reply = agent.review_safely(_task("builder"), logging.getLogger("t"))
    assert (reply.project_id, reply.team) == ("p1", "builder")
    issues = messages.decode_issue(reply)
    assert [(i.check, i.team, i.severity) for i in core.errors(issues)] == [
        ("review_failed", "reviewer", "error")
    ]
    assert "KeyError" in issues[0].message and "p1 failed" in caplog.text


def test_review_safely_fails_closed_on_a_malformed_payload():
    import logging

    from reviewer import agent, core
    from shared import messages

    msg = messages.Task(project_id="p2", team="ideator", payload="{}")
    reply = agent.review_safely(msg, logging.getLogger("t"))
    assert reply.project_id == "p2" and core.errors(messages.decode_issue(reply))
