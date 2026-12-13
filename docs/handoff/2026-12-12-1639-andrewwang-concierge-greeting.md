# Concierge: ask what to build instead of designing "hello"
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/concierge-greeting

**Changed** (Owner A folders, edited at Andrew's request; Kasra please review):
- `concierge/core.py`: `is_device_request()` (greetings/small talk like "hello", "hey
  there", "thanks", "what can you do?" -> False; anything with other words stays a
  request), intake questions + card (`INTAKE_QUESTIONS`, `INTAKE_CHOICES`,
  `intake_reply()`), `intake_prompt()` (card answers -> "Sound an alarm, sensing soil
  moisture"), and `Conversation.kind` (`"questions"` default, `"intake"`; old stored
  conversations still load).
- `concierge/chat.py`: small talk with no open conversation -> intake reply, nothing is
  designed. Next message: card answers or the user's own words start a normal request
  (Questioner may still ask its follow-ups once); more small talk asks again; skip ->
  help text, conversation cleared.
- `questioner/core.py`: prompt rule for off-topic messages the word list misses: no
  inputs/outputs, summary "Not a device request yet", ask what to build (the existing
  "vague request rejected by review still asks" path then shows the questions).
- Tests in `concierge/tests/test_chat.py` and `test_core.py`.

**Broken / known issues:** the word list is English-only; other off-topic text relies on
the LLM rule (no LLM key -> fixture fallback still designs the demo for those).
**Next:** restart the running Concierge (`hardware-helper`) after merge and send "hello".
