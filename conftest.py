"""Repo-wide pytest setup. Co-owned."""

import pytest


@pytest.fixture(autouse=True)
def _no_paid_api_calls(monkeypatch):
    """Tests never call ASI:One, even if a developer's .env has a key.

    Set (not delete) the variable: load_dotenv() won't override an existing env var.
    """
    monkeypatch.setenv("ASI1_API_KEY", "")
