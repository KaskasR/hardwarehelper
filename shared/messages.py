"""uAgents transport models exchanged between agents.

uagents.Model is pydantic v1 under the hood, while shared/schemas.py is pydantic v2,
so we never embed schema objects here. Each message carries a project_id and a JSON
string payload; use `encode` / `decode_*` to convert.

Payload shapes:
- Task:   {"state": ProjectState, "feedback": [schemas.Issue, ...]}
- Result: {"updates": {<section field>: value, ...}}
- Issue:  {"issues": [schemas.Issue, ...]}

Note: messages.Issue (transport) is not schemas.Issue (data). Import the modules,
not the names, to keep them apart: `from shared import messages, schemas`.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import TypeAdapter
from pydantic_core import to_json
from uagents import Model

from shared import schemas


class Task(Model):
    project_id: str
    team: str
    payload: str


class Result(Model):
    project_id: str
    team: str
    payload: str


class Issue(Model):
    project_id: str
    team: str
    payload: str


def encode(obj: Any) -> str:
    """Serialize dicts/lists containing pydantic v2 models to a JSON string."""
    return to_json(obj).decode()


_issue_list = TypeAdapter(list[schemas.Issue])


def make_task(state: schemas.ProjectState, team: str, feedback: list[schemas.Issue]) -> Task:
    return Task(
        project_id=state.project_id,
        team=team,
        payload=encode({"state": state, "feedback": feedback}),
    )


def decode_task(msg: Task) -> tuple[schemas.ProjectState, list[schemas.Issue]]:
    data = json.loads(msg.payload)
    state = schemas.ProjectState.model_validate(data["state"])
    return state, _issue_list.validate_python(data.get("feedback", []))


def make_result(project_id: str, team: str, updates: dict[str, Any]) -> Result:
    return Result(project_id=project_id, team=team, payload=encode({"updates": updates}))


def decode_result(msg: Result) -> dict[str, Any]:
    """Raw JSON updates; pass to schemas.apply_result, which validates them."""
    return json.loads(msg.payload)["updates"]


def make_issue(project_id: str, team: str, issues: list[schemas.Issue]) -> Issue:
    return Issue(project_id=project_id, team=team, payload=encode({"issues": issues}))


def decode_issue(msg: Issue) -> list[schemas.Issue]:
    return _issue_list.validate_python(json.loads(msg.payload)["issues"])
