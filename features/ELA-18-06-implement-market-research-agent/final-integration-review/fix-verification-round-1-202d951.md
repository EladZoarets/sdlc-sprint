<!-- fix-verification-start -->

# Fix verification — ELA-18

## FIR-01 — Successful research depends on the unconfirmed assumption A-02
- Root cause addressed: yes — `agent-workspace/apps/api/src/agent_workspace_api/research.py` now carries the schema in the system prompt (line 149), resends once without `response_format` after a 400 (lines 184-187) and strips a fence around the whole answer before validation (line 240), so provider enforcement of `response_format` is no longer the only success path.
- Original scenario now succeeds: yes — A rejected combination is retried without `response_format` within the same attempt, and an ignored `response_format` leaves the model with the schema and a fenced answer is accepted; this is shown with mock transports only, and A-02 itself remains unverified against the real provider.
- No existing test weakened: yes — The assertions in `agent-workspace/apps/api/tests/test_research.py` still require permanent failure for 400/401/402/403/404 (now also counting requests, line 437) and retry for invalid model output; the pre-fix text of this file is not in the bundle, so this rests on the post-fix content.
- Risk not merely relocated: yes — The resent answer goes through the same strict `ModelOutput` validation and citation filtering, and a second 400 still fails as `research.provider_rejected`.
- Behavioral test present: yes — `agent-workspace/apps/api/tests/test_research.py:189` drives the 400 fallback through the worker to a succeeded run, and line 210 covers fenced answers.
- Cross-task invariants hold: yes — Error codes, retry classes and the artifact shape the panel reads are unchanged; each of the two requests has its own timeout, but at the defaults (2 x 120 s against a 300 s lease) both fit inside the lease, and only a non-default setting combined with a very slow 400 could exceed it.

Remaining defects: none

Verdict: verified

<!-- fix-verification-end -->

Fix verification: 1 of 1 findings verified.
