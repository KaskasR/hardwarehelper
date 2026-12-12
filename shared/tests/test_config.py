import pytest

from shared.config import AGENTS, ConfigError, agent_address, agent_settings


def test_dev_requires_dev_name():
    with pytest.raises(ConfigError, match="DEV_NAME"):
        agent_settings("concierge", {"AGENT_ENV": "dev", "CONCIERGE_SEED": "s"})


def test_dev_name_suffix():
    s = agent_settings("builder", {"AGENT_ENV": "dev", "DEV_NAME": "kasra", "BUILDER_SEED": "s"})
    assert s.name == "builder-dev-kasra"
    assert s.agent_kwargs()["seed"] == "s"


def test_prod_plain_name():
    s = agent_settings("reviewer", {"AGENT_ENV": "prod", "REVIEWER_SEED": "s"})
    assert s.name == "reviewer" and s.env == "prod"


def test_seed_required():
    with pytest.raises(ConfigError, match="IDEATOR_SEED"):
        agent_settings("ideator", {"AGENT_ENV": "prod"})


def test_bad_env_and_unknown_agent():
    with pytest.raises(ConfigError):
        agent_settings("concierge", {"AGENT_ENV": "staging", "CONCIERGE_SEED": "s"})
    with pytest.raises(ConfigError):
        agent_settings("nope", {"AGENT_ENV": "prod"})


def test_ports_unique_and_overridable():
    env = {"AGENT_ENV": "prod", **{f"{a.upper()}_SEED": "s" for a in AGENTS}}
    ports = {agent_settings(a, env).port for a in AGENTS}
    assert len(ports) == len(AGENTS)
    assert agent_settings("questioner", {**env, "QUESTIONER_PORT": "9100"}).port == 9100


def test_agent_address():
    assert agent_address("builder", {"BUILDER_ADDRESS": "agent1xyz"}) == "agent1xyz"
    assert agent_address("builder", {}) is None


def test_agent_address_derived_from_seed(monkeypatch):
    """Matches the address the real agent reports for the same seed."""
    from builder.agent import build_agent

    env = {"AGENT_ENV": "prod", "BUILDER_SEED": "pytest-derive-seed"}
    derived = agent_address("builder", env)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    assert derived == build_agent().address
    assert agent_address("builder", {**env, "BUILDER_ADDRESS": "agent1override"}) == (
        "agent1override"
    )


def test_mailbox_defaults_and_endpoints():
    env = {"AGENT_ENV": "prod", **{f"{a.upper()}_SEED": "s" for a in AGENTS}}
    concierge = agent_settings("concierge", env)
    assert concierge.mailbox and concierge.endpoint is None
    assert "endpoint" not in concierge.agent_kwargs()
    builder = agent_settings("builder", env)
    assert not builder.mailbox
    assert builder.endpoint == "http://127.0.0.1:8004/submit"
    assert builder.agent_kwargs()["endpoint"] == ["http://127.0.0.1:8004/submit"]


def test_mailbox_overrides():
    env = {"AGENT_ENV": "prod", "BUILDER_SEED": "s", "CONCIERGE_SEED": "s"}
    assert agent_settings("builder", {**env, "AGENT_MAILBOX": "true"}).mailbox
    assert agent_settings("builder", {**env, "BUILDER_MAILBOX": "yes"}).mailbox
    off = {**env, "AGENT_MAILBOX": "true", "CONCIERGE_MAILBOX": "false"}
    assert not agent_settings("concierge", off).mailbox
    hosted = agent_settings("builder", {**env, "AGENT_HOST": "10.0.0.5"})
    assert hosted.endpoint == "http://10.0.0.5:8004/submit"


def test_blank_values_from_env_example_use_defaults():
    env = {"AGENT_ENV": "prod", "CONCIERGE_SEED": "s", "CONCIERGE_PORT": "", "AGENT_MAILBOX": ""}
    s = agent_settings("concierge", env)
    assert s.port == 8001 and s.mailbox is True
    assert agent_settings("concierge", {**env, "AGENT_MAILBOX": "false"}).mailbox is False
