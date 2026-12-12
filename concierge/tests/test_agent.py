from concierge import core
from concierge.agent import build_agent, load_conversation, save_conversation


def test_agent_builds(monkeypatch):
    """Wiring smoke test: constructs the uAgent without running it (no network)."""
    monkeypatch.setenv("AGENT_ENV", "dev")
    monkeypatch.setenv("DEV_NAME", "pytest")
    monkeypatch.setenv("CONCIERGE_SEED", "pytest-only-seed-concierge")
    agent = build_agent()
    assert agent.name == "concierge-dev-pytest"
    assert agent.address.startswith("agent1")


class FakeStorage:
    """Same interface as uagents' KeyValueStore."""

    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value):
        self.data[key] = value

    def has(self, key):
        return key in self.data

    def remove(self, key):
        del self.data[key]


def test_conversation_roundtrip_and_clear():
    storage = FakeStorage()
    conv = core.Conversation(prompt="p", questions=["q?"], state={"a": 1}, updated_at=1.0)
    save_conversation(storage, "agent1x", conv)
    assert load_conversation(storage, "agent1x") == conv
    assert load_conversation(storage, "agent1other") is None
    save_conversation(storage, "agent1x", None)
    assert storage.data == {}
    save_conversation(storage, "agent1x", None)  # clearing twice is fine


def test_stale_conversation_is_dropped():
    storage = FakeStorage()
    storage.set("conversation:agent1x", {"old": "format"})
    assert load_conversation(storage, "agent1x") is None
    assert storage.data == {}
