from concierge.agent import build_agent


def test_agent_builds(monkeypatch):
    """Wiring smoke test: constructs the uAgent without running it (no network)."""
    monkeypatch.setenv("AGENT_ENV", "dev")
    monkeypatch.setenv("DEV_NAME", "pytest")
    monkeypatch.setenv("CONCIERGE_SEED", "pytest-only-seed-concierge")
    agent = build_agent()
    assert agent.name == "concierge-dev-pytest"
    assert agent.address.startswith("agent1")
