# LCSC price and stock lookup (Builder)
2026-12-12 · Andrewwang1003 (with Claude Code) · andrewwang/lcsc-client-v2

**Changed:** `builder/lcsc.py` is a client for the official LCSC Open API (signed requests,
10 s timeout, 10-minute cache per C-number). It returns None, so prices stay null, when
there are no `LCSC_API_KEY`/`LCSC_API_SECRET`, for `C_TODO`, and on HTTP errors, timeouts
or malformed bodies. It never raises to the agent, and it never logs the signed URL or the
secret. Only lines that LCSC actually priced become `source: "LIVE"`. Stock-only answers
leave the line as it was. `builder/agent.py` has a new `apply_lcsc(updates)` step, run in
a thread after the compile. With no lines priced it leaves `core.run`'s BOM and quote
exactly as they were. Otherwise it recomputes the quote with `core.make_quote`, which is
LIVE only if every line is LIVE, and adds the "Pricing and stock: LCSC." credit. Tests in
`builder/tests/test_lcsc.py` and `builder/tests/test_agent.py` use fake fetchers only.

**Broken / known issues:** Prices stay null everywhere until the LCSC API key is active.
**Human to-do:** get the key approved, whitelist the server IP, and set `LCSC_API_KEY` and
`LCSC_API_SECRET` on the server only (never in git). Fields marked `# UNVERIFIED:` in
`lcsc.py` (product number in the path, tier currency) need checking against one real
response. Lookups run one after another, so a slow API can add up to 10 s per BOM line.
The in-process pipeline (`pipeline.py`) does not call LCSC yet. Only the Builder agent does.

**Next:** add an LCSC_LOOKUP step to `pipeline.py` that calls `builder.agent.apply_lcsc`
(or `builder.lcsc.enrich_bom`) after the Builder, so the no-network flow and the agent
flow match. `pipeline.py` is co-owned: for Kasra, or agree on it first.
