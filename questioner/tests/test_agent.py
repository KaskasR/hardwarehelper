from questioner.agent import build_agent


def test_agent_builds(monkeypatch):
    """Wiring smoke test: constructs the uAgent without running it (no network)."""
    monkeypatch.setenv("AGENT_ENV", "dev")
    monkeypatch.setenv("DEV_NAME", "pytest")
    monkeypatch.setenv("QUESTIONER_SEED", "pytest-only-seed-questioner")
    agent = build_agent()
    assert agent.name == "questioner-dev-pytest"
    assert agent.address.startswith("agent1")
