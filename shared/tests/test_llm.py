"""shared/llm.py with the HTTP layer faked: these tests never reach the network."""

import io
import json
import urllib.error

import pytest

from shared import llm

MESSAGES = [{"role": "user", "content": "hi"}]
SCHEMA = {"type": "object", "additionalProperties": False, "required": [], "properties": {}}


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def sent(monkeypatch):
    """Patch urlopen; returns a dict that records the request and holds the reply."""
    box = {"reply": {"choices": [{"message": {"content": '{"ok": true}'}}]}}

    def fake_urlopen(request, timeout):
        box["request"], box["timeout"] = request, timeout
        if isinstance(box["reply"], Exception):
            raise box["reply"]
        raw = box["reply"] if isinstance(box["reply"], bytes) else json.dumps(box["reply"])
        return FakeResponse(raw if isinstance(raw, bytes) else raw.encode())

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)
    return box


def _call():
    return llm.chat_json(MESSAGES, SCHEMA, name="thing", api_key="k", model="m")


def test_chat_json_request_and_reply(sent):
    assert _call() == '{"ok": true}'
    req = sent["request"]
    assert req.full_url == llm.API_URL and req.get_method() == "POST"
    assert req.get_header("Authorization") == "Bearer k"
    body = json.loads(req.data)
    assert body["model"] == "m" and body["messages"] == MESSAGES
    fmt = body["response_format"]
    assert fmt["type"] == "json_schema"
    assert fmt["json_schema"] == {"name": "thing", "strict": True, "schema": SCHEMA}


@pytest.mark.parametrize(
    "reply",
    [
        urllib.error.HTTPError(llm.API_URL, 401, "Unauthorized", {}, io.BytesIO(b"bad key")),
        urllib.error.URLError("no route"),
        TimeoutError("slow"),
        b"<html>not json</html>",
        {"choices": []},
        {"error": "x"},
    ],
)
def test_chat_json_errors_become_llm_error(sent, reply):
    sent["reply"] = reply
    with pytest.raises(llm.LLMError):
        _call()


def test_settings(monkeypatch):
    monkeypatch.setenv("ASI1_API_KEY", "")
    assert llm.settings()[0] == ""
    monkeypatch.setenv("ASI1_API_KEY", " k ")
    monkeypatch.setenv("ASI1_MODEL", "")
    assert llm.settings() == ("k", "asi1-mini")
    monkeypatch.setenv("ASI1_MODEL", "asi1")
    assert llm.settings()[1] == "asi1"


class FakeLLM:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def __call__(self, messages):
        self.calls.append(messages)
        return self.replies.pop(0)


def _parse(text):
    data = json.loads(text)  # JSONDecodeError is a ValueError
    if "n" not in data:
        raise ValueError("missing n")
    return data["n"]


def test_ask_json_first_reply_ok():
    fake = FakeLLM('{"n": 1}')
    assert llm.ask_json(MESSAGES, fake, _parse) == 1
    assert fake.calls == [MESSAGES]


def test_ask_json_feeds_error_back_on_retry():
    fake = FakeLLM('{"x": 0}', '{"n": 2}')
    assert llm.ask_json(MESSAGES, fake, _parse) == 2
    retry = fake.calls[1]
    assert retry[: len(MESSAGES)] == MESSAGES
    assert retry[-2] == {"role": "assistant", "content": '{"x": 0}'}
    assert retry[-1]["role"] == "user" and "missing n" in retry[-1]["content"]


def test_ask_json_gives_up():
    fake = FakeLLM("nope", "still nope")
    with pytest.raises(llm.LLMError, match="no valid spec after 2 attempts"):
        llm.ask_json(MESSAGES, fake, _parse, what="spec")
    assert len(fake.calls) == 2


def test_ask_json_does_not_swallow_other_errors():
    def boom(messages):
        raise llm.LLMError("HTTP 500")

    with pytest.raises(llm.LLMError, match="HTTP 500"):
        llm.ask_json(MESSAGES, boom, _parse)
