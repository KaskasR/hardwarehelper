# Follow-up questions as an ASI:One interactive card
2026-12-12 · KaskasR (with Claude Code) · kasra/question-cards

**Changed:**
- Questioner LLM returns 2-4 answer options per open question → `QuestionerSection.choices`
  (schema field added in #16).
- `concierge/core.py`: `question_card()` builds a `custom` card (dropdown per question,
  free-text if no options, "Anything else?" box, Skip + "Design it" buttons);
  `card_metadata()`; `read_card_reply()` parses the card's reply (JSON for direct
  @mentions, prose naming the action via the ASI:One planner). The text reply still lists
  questions with options, so clients without cards work as before.
- `concierge/chat.py` returns a `Reply(text, card)`; `concierge/agent.py` sends the card as
  `MetadataContent`.
- `.gitignore`: `agent1*_data.json` (agent storage file had been committed by mistake in #16).
**Card format source:** innovationlab.fetch.ai interactive-cards page + Agentverse
element-tree-primitives (checked 2026-12-12). Tests enforce the documented shape.
**Broken / known issues:**
- Whether ASI:One/Agentverse actually renders our card: verify in
  https://asi1.ai/developer/card-playground and live chat (see PR).
- One unexplained batch where asi1-mini asked no questions 5/5 times; minutes later 5/5 asked.
**Next:** A: Concierge → real agent-to-agent messaging; deploy prep.
