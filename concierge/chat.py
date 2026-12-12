"""One chat turn: decide whether to ask follow-up questions or deliver the design.

Owner A. Calls the pipeline (so it may hit the network via the LLM stages), but has no
uagents imports: agent.py handles transport and storage, this module handles the flow.

Flow per sender:
  new request  -> run the questioner stage
                  -> open questions?  ask them, remember the conversation
                  -> none?            finish the pipeline, reply with the package
  next message -> "skip"-like?        finish with the first spec (assumptions stand)
               -> otherwise           treat it as the answers: re-run everything with
                                      request + answers, never ask a second time
  "start over" or 30 min idle -> forget the conversation
"""

from __future__ import annotations

import logging

import pipeline
from concierge import core
from shared.schemas import ProjectState

log = logging.getLogger(__name__)

FIRST_AFTER_QUESTIONER = "ideator"


def _error_reply(exc: Exception) -> str:
    if isinstance(exc, pipeline.PipelineFailed):
        return f"Sorry, the design did not pass review: {exc}"
    log.exception("pipeline error", exc_info=exc)
    return f"Sorry, something went wrong while designing that ({type(exc).__name__}). Try again."


def _design_reply(fn, *args, **kwargs) -> str:
    """Run a pipeline call and render the package, or a friendly error."""
    try:
        state = fn(*args, **kwargs)
    except Exception as exc:  # never crash the chat handler; tell the user instead
        return _error_reply(exc)
    return core.render_package(state)


def respond(
    conv: core.Conversation | None, text: str, now: float
) -> tuple[str, core.Conversation | None]:
    """Reply to one message. Returns (reply text, conversation to store or None to clear)."""
    text = core.clean_prompt(text)
    if not text:
        return core.HELP_TEXT, conv

    if conv is not None and core.wants_reset(text):
        return core.RESET_TEXT, None
    if conv is not None and core.is_expired(conv, now):
        conv = None

    if conv is None:
        return _start(text, now)

    if core.wants_skip(text):
        state = ProjectState.model_validate(conv.state)
        return _design_reply(pipeline.resume, state, start_at=FIRST_AFTER_QUESTIONER), None

    prompt = core.merge_answers(conv.prompt, conv.questions, text)
    return _design_reply(pipeline.run, prompt), None


def _start(prompt: str, now: float) -> tuple[str, core.Conversation | None]:
    try:
        state = pipeline.run(prompt, stop_after="questioner")
    except Exception as exc:
        return _error_reply(exc), None

    spec = state.questioner.spec
    questions = list(spec.open_questions) if spec else []
    if questions:
        conv = core.Conversation(
            prompt=prompt,
            questions=questions,
            state=state.model_dump(mode="json"),
            updated_at=now,
        )
        return core.format_questions(questions), conv

    return _design_reply(pipeline.resume, state, start_at=FIRST_AFTER_QUESTIONER), None
