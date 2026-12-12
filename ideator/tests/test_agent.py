from ideator.agent import build_agent


def test_agent_builds(monkeypatch):
    """Wiring smoke test: constructs the uAgent without running it (no network)."""
    monkeypatch.setenv("AGENT_ENV", "dev")
    monkeypatch.setenv("DEV_NAME", "pytest")
    monkeypatch.setenv("IDEATOR_SEED", "pytest-only-seed-ideator")
    agent = build_agent()
    assert agent.name == "ideator-dev-pytest"
    assert agent.address.startswith("agent1")
