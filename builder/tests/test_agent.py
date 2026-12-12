from builder.agent import build_agent


def test_agent_builds(monkeypatch):
    """Wiring smoke test: constructs the uAgent without running it (no network)."""
    monkeypatch.setenv("AGENT_ENV", "dev")
    monkeypatch.setenv("DEV_NAME", "pytest")
    monkeypatch.setenv("BUILDER_SEED", "pytest-only-seed-builder")
    agent = build_agent()
    assert agent.name == "builder-dev-pytest"
    assert agent.address.startswith("agent1")
