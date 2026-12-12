from shared import messages, schemas


def _state() -> schemas.ProjectState:
    return schemas.ProjectState(project_id="p1", prompt="hello", fixture_id="temp_oled")


def test_task_roundtrip():
    issue = schemas.Issue(check="c", team="ideator", message="m")
    msg = messages.make_task(_state(), "ideator", [issue])
    assert msg.project_id == "p1"
    state, feedback = messages.decode_task(msg)
    assert state == _state() and feedback == [issue]


def test_result_roundtrip_feeds_apply_result():
    spec = schemas.Spec(summary="s", power="USB", source="FIXTURE")
    msg = messages.make_result("p1", "questioner", {"spec": spec})
    updates = messages.decode_result(msg)
    assert schemas.apply_result(_state(), "questioner", updates).questioner.spec == spec


def test_issue_roundtrip():
    issues = [schemas.Issue(check="c", team="builder", message="m", severity="warning")]
    assert messages.decode_issue(messages.make_issue("p1", "builder", issues)) == issues


def test_chat_protocol_imports():
    """Guards the verified Chat Protocol import path against dependency upgrades."""
    from uagents_core.contrib.protocols.chat import (  # noqa: F401
        ChatAcknowledgement,
        ChatMessage,
        TextContent,
        chat_protocol_spec,
    )

    assert chat_protocol_spec.name == "AgentChatProtocol"
