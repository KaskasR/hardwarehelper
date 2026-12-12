# Concierge serves several users at once; terminal chat client
2026-12-12 · KaskasR (with Claude Code) · kasra/concierge-concurrency

**Changed:** Concierge `handle_messages_concurrently=True`, so a second user no longer
waits for the first design. New `scripts/chat_client.py`: chats with a running Concierge
from the terminal (Agent Chat Protocol, throwaway client agent), several turns, prints
reply times. README "Develop" mentions it.
**Verified live (all five agents, Concierge on a local endpoint via CONCIERGE_MAILBOX=false):**
one design in 11.5 s (incl. compile); two simultaneous chats answered in 9.6 s and 13.3 s
(overlapping); "something for my desk" → 3 questions + card → "skip" → design.
**Note:** team agents still handle one Task at a time; simultaneous designs queue briefly
at each stage (seconds).
