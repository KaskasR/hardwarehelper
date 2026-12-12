from concierge.agent import build_agent


def test_agent_builds(monkeypatch):
    """Wiring smoke test: constructs the uAgent without running it (no network)."""
    monkeypatch.setenv("AGENT_ENV", "dev")
    monkeypatch.setenv("DEV_NAME", "pytest")
    monkeypatch.setenv("CONCIERGE_SEED", "pytest-only-seed-concierge")
    agent = build_agent()
    assert agent.name == "concierge-dev-pytest"
    assert agent.address.startswith("agent1")


def test_reply_text_strips_mentions():
    from concierge.agent import reply_text

    reply = reply_text("@agent1qdzf temperature display with an OLED")
    assert reply.startswith("# Circuit design: temperature display with an OLED\n")
    assert reply_text("@agent1qdzf").startswith("Describe the device")


def test_reply_text_survives_errors(monkeypatch):
    import pipeline
    from concierge.agent import reply_text

    def boom(prompt):
        raise RuntimeError("network down")

    monkeypatch.setattr(pipeline, "run", boom)
    assert reply_text("temperature display").startswith("Sorry, something went wrong")
