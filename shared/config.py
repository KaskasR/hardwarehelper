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
    env: Literal["dev", "prod"]

    def agent_kwargs(self) -> dict:
        """Keyword arguments for uagents.Agent(...)."""
        return {"name": self.name, "seed": self.seed, "port": self.port, "mailbox": self.mailbox}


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
    mailbox_raw = env.get("AGENT_MAILBOX", "").strip().lower() or "true"
    mailbox = mailbox_raw in ("1", "true", "yes")
    return AgentSettings(team=team, name=name, seed=seed, port=port, mailbox=mailbox, env=mode)


def agent_address(team: str, environ: Mapping[str, str] | None = None) -> str | None:
    """Address of another agent (<TEAM>_ADDRESS), for when the Concierge calls teams."""
    return _env(environ).get(f"{team.upper()}_ADDRESS") or None
