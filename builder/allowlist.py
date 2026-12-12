"""Which senders a team agent accepts Tasks from. Pure: no network, no uagents.

Owner B. Used by builder/agent.py and reviewer/agent.py.

Only the Concierge may hand a team agent work: anyone else who learns a team agent's
address could otherwise make it run the pipeline (and spend ASI:One / LCSC quota).
The Concierge's address comes from shared.config.agent_address("concierge"):
CONCIERGE_ADDRESS if set, otherwise derived from CONCIERGE_SEED.

If that address is unknown (neither variable set):
- AGENT_ENV=dev  -> accept every sender and warn once at startup (local experiments,
                    e.g. a team agent started on its own, keep working);
- AGENT_ENV=prod -> accept nobody (fail closed) and log an error at startup.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from shared.config import agent_address, agent_env


@dataclass(frozen=True)
class SenderPolicy:
    """`allowed` is the Concierge address, or None when it is unknown."""

    allowed: str | None
    env: Literal["dev", "prod"]

    def accepts(self, sender: str) -> bool:
        if self.allowed is not None:
            return sender == self.allowed
        return self.env == "dev"

    def startup_message(self) -> tuple[Literal["info", "warning", "error"], str]:
        """(log level, line) describing the policy, for the agent's startup log."""
        if self.allowed is not None:
            return "info", f"accepting tasks only from the Concierge ({self.allowed})"
        if self.env == "dev":
            return "warning", (
                "Concierge address unknown (set CONCIERGE_ADDRESS or CONCIERGE_SEED): "
                "dev mode, accepting tasks from ANY sender"
            )
        return "error", (
            "Concierge address unknown (set CONCIERGE_ADDRESS or CONCIERGE_SEED): "
            "prod mode, ignoring ALL tasks"
        )

    def rejection_message(self, sender: str) -> str:
        return f"ignored task from {sender}: not the Concierge"


def sender_policy(environ: Mapping[str, str] | None = None) -> SenderPolicy:
    """Policy from the environment (.env + os.environ unless `environ` is given)."""
    return SenderPolicy(allowed=agent_address("concierge", environ), env=agent_env(environ))
