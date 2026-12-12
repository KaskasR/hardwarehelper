"""Settings loaded from the environment (.env in dev, real env vars in prod).

AGENT_ENV=dev  -> DEV_NAME is required; agent names get "-dev-<DEV_NAME>" appended so
                  two developers never register the same agent name.
AGENT_ENV=prod -> names are the plain team names; seeds live only on the server.

Each agent's seed comes from <TEAM>_SEED (e.g. CONCIERGE_SEED). Two processes with the
same seed share one address and steal each other's messages, so never share seeds
between developers or between dev and prod.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel

AGENTS = ("concierge", "questioner", "ideator", "builder", "reviewer")
DEFAULT_PORTS = {name: 8001 + i for i, name in enumerate(AGENTS)}


class ConfigError(RuntimeError):
    pass


class AgentSettings(BaseModel):
    team: str
    name: str
    seed: str
    port: int
    mailbox: bool
    endpoint: str | None = None  # set when not using a mailbox
    env: Literal["dev", "prod"]

    def agent_kwargs(self) -> dict:
        """Keyword arguments for uagents.Agent(...)."""
        kwargs = {"name": self.name, "seed": self.seed, "port": self.port, "mailbox": self.mailbox}
        if self.endpoint:
            kwargs["endpoint"] = [self.endpoint]
        return kwargs


def _env(environ: Mapping[str, str] | None) -> Mapping[str, str]:
    if environ is not None:
        return environ
    load_dotenv()
    return os.environ


def agent_env(environ: Mapping[str, str] | None = None) -> Literal["dev", "prod"]:
    value = _env(environ).get("AGENT_ENV", "dev").strip().lower()
    if value not in ("dev", "prod"):
        raise ConfigError(f"AGENT_ENV must be 'dev' or 'prod', got {value!r}")
    return value  # type: ignore[return-value]


def agent_settings(team: str, environ: Mapping[str, str] | None = None) -> AgentSettings:
    """Settings for one agent. Pass `environ` in tests; otherwise .env + os.environ."""
    if team not in AGENTS:
        raise ConfigError(f"unknown agent {team!r}; expected one of {AGENTS}")
    env = _env(environ)
    mode = agent_env(env)

    name = team
    if mode == "dev":
        dev_name = env.get("DEV_NAME", "").strip()
        if not dev_name:
            raise ConfigError("AGENT_ENV=dev requires DEV_NAME (e.g. DEV_NAME=kasra) in .env")
        name = f"{team}-dev-{dev_name}"

    seed_var = f"{team.upper()}_SEED"
    seed = env.get(seed_var, "").strip()
    if not seed:
        raise ConfigError(f"{seed_var} is not set. Put a long random string in .env.")

    port_raw = env.get(f"{team.upper()}_PORT", "").strip()  # blank in .env = default
    port = int(port_raw) if port_raw else DEFAULT_PORTS[team]
    mailbox = _mailbox(team, env)
    endpoint = None
    if not mailbox:
        host = env.get("AGENT_HOST", "").strip() or "127.0.0.1"
        endpoint = f"http://{host}:{port}/submit"
    return AgentSettings(
        team=team, name=name, seed=seed, port=port, mailbox=mailbox, endpoint=endpoint, env=mode
    )


# Only the Concierge must be reachable from outside (ASI:One), so only it uses an
# Agentverse mailbox by default. Team agents listen on a local endpoint; all five run on
# one machine (laptop in dev, the server in prod).
DEFAULT_MAILBOX = {name: name == "concierge" for name in AGENTS}


def _mailbox(team: str, env: Mapping[str, str]) -> bool:
    """<TEAM>_MAILBOX, else AGENT_MAILBOX (all agents), else DEFAULT_MAILBOX."""
    for var in (f"{team.upper()}_MAILBOX", "AGENT_MAILBOX"):
        raw = env.get(var, "").strip().lower()
        if raw:
            return raw in ("1", "true", "yes")
    return DEFAULT_MAILBOX[team]


def agent_address(team: str, environ: Mapping[str, str] | None = None) -> str | None:
    """Address of another agent, for when the Concierge calls teams.

    <TEAM>_ADDRESS if set; otherwise derived from <TEAM>_SEED (an agent's address is a
    pure function of its seed), which works whenever all agents share one .env.
    """
    env = _env(environ)
    explicit = env.get(f"{team.upper()}_ADDRESS", "").strip()
    if explicit:
        return explicit
    seed = env.get(f"{team.upper()}_SEED", "").strip()
    if not seed:
        return None
    from uagents_core.identity import Identity  # local import: keep config light

    return Identity.from_seed(seed, 0).address
