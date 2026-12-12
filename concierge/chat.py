"""One chat turn: decide whether to ask follow-up questions or deliver the design.

Owner A. No uagents imports: agent.py handles transport and storage, this module handles
the flow. How the teams are reached (in-process or via the team agents) is the `runner`
(see concierge/remote.py).

Flow per sender:
  new request  -> run the questioner stage
                  -> open questions?  ask them (text + card), remember the conversation
                  -> none?            finish the pipeline, reply with the package
  next message -> card Skip / "skip"-like  finish with the first spec (assumptions stand)
               -> card Design it / text    re-run everything with request + answers,
                                           never ask a second time
  "start over" or 30 min idle -> forget the conversation
"""

from __future__ import annotations

import logging

import pipeline
from concierge import core
from concierge.remote import AgentUnavailable, LocalRunner, Runner
from shared.schemas import ProjectState

log = logging.getLogger(__name__)

FIRST_AFTER_QUESTIONER = "ideator"

Turn = tuple[core.Reply, core.Conversation | None]


def _error_reply(exc: Exception) -> str:
    if isinstance(exc, pipeline.PipelineFailed):
        return f"Sorry, the design did not pass review: {exc}"
    if isinstance(exc, AgentUnavailable):
        log.error("%s", exc)
        return f"Sorry, {exc}. Please try again in a minute."
    log.exception("pipeline error", exc_info=exc)
    return f"Sorry, something went wrong while designing that ({type(exc).__name__}). Try again."


async def _design(coro) -> core.Reply:
    """Await a runner call and render the package, or a friendly error."""
    try:
        state = await coro
    except Exception as exc:  # never crash the chat handler; tell the user instead
        return core.Reply(text=_error_reply(exc))
    return core.Reply(text=core.render_package(state))


async def respond(
    conv: core.Conversation | None, text: str, now: float, runner: Runner | None = None
) -> Turn:
    """Reply to one message. Returns (reply, conversation to store or None to clear)."""
    runner = runner or LocalRunner()
    text = core.clean_prompt(text)
    if not text:
        return core.Reply(text=core.HELP_TEXT), conv

    if conv is not None and core.wants_reset(text):
        return core.Reply(text=core.RESET_TEXT), None
    if conv is not None and core.is_expired(conv, now):
        conv = None

    if conv is None:
        return await _start(text, now, runner)

    card = core.read_card_reply(text, conv.questions)
    if card is not None:
        kind, answers = card
    else:
        kind, answers = ("skip", "") if core.wants_skip(text) else ("answers", text)

    if kind == "skip":
        state = ProjectState.model_validate(conv.state)
        return await _design(runner.resume(state, FIRST_AFTER_QUESTIONER)), None

    prompt = core.merge_answers(conv.prompt, conv.questions, answers)
    return await _design(runner.run(prompt)), None


async def _start(prompt: str, now: float, runner: Runner) -> Turn:
    try:
        state = await runner.run(prompt, stop_after="questioner")
    except pipeline.PipelineFailed as exc:
        # A vague request can fail review ("no inputs and no outputs") precisely because
        # the Questioner is waiting for the user's answers. Ask them instead of failing.
        spec = exc.state.questioner.spec
        if not (spec and spec.open_questions):
            return core.Reply(text=_error_reply(exc)), None
        state = exc.state
    except Exception as exc:
        return core.Reply(text=_error_reply(exc)), None

    spec = state.questioner.spec
    questions = list(spec.open_questions) if spec else []
    if questions:
        choices = state.questioner.choices
        conv = core.Conversation(
            prompt=prompt,
            questions=questions,
            state=state.model_dump(mode="json"),
            updated_at=now,
        )
        reply = core.Reply(
            text=core.format_questions(questions, choices),
            card=core.card_metadata(core.question_card(questions, choices)),
        )
        return reply, conv

    return await _design(runner.resume(state, FIRST_AFTER_QUESTIONER)), None
