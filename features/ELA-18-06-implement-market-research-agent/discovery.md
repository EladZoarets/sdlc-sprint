---
feature_id: ELA-18-06-implement-market-research-agent
generated_at: '2026-12-12T14:48:11.567397+00:00'
discovery_version: 1
questions_asked: 0
questions_answered: 0
---

## Synthesis for Architect

Build an executable research path for the research stage only, launched from a venture, producing a structured report (competitors, customer hypotheses, risks, go/no-go) that persists and can be approved or rejected. The key constraint is evidence integrity (AC3): as an assumption under --auto, only URLs returned as OpenRouter web search citations count as verifiable, other claims are marked unverified, and model-supplied URLs are never fetched. The current executor receives only stage kind and run id, serves all six stages and retries any exception, so it needs venture input, per-stage dispatch and non-retried permanent errors without breaking the restart test or requiring an LLM secret in CI. No questions were asked, so every choice listed below is an assumption rather than a developer decision.

## Codebase Context

All paths are under `agent-workspace/`.

- `apps/api/src/agent_workspace_api/worker.py` — `ArtifactDraft`, sync `Executor=(StageKind, run_id)`, retries up to `run_max_attempts`, 300s lease with no heartbeat
- `apps/api/src/agent_workspace_api/main.py` — wires one executor for all stages
- `apps/api/src/agent_workspace_api/routes/workflow.py` — runs, artifacts, approve and reject endpoints
- `apps/api/src/agent_workspace_api/models.py` — `Artifact` is unique on (run_id, kind) with no version column; venture input is name and description
- `apps/api/src/agent_workspace_api/settings.py` — place for bounded model settings and a `SecretStr` key
- `apps/api/pyproject.toml` — `httpx` is dev-only and must move to runtime (with `uv.lock`); no LLM SDK or search provider
- `apps/web/src/lib/api.ts` — no client for runs, artifacts or approval
- `apps/web/src/pages/venture-workspace.tsx` — approve and reject are local state; artifact shape differs from `ArtifactOut`
- `apps/web/src/App.tsx` — venture route has no `:id`

Patterns to follow: the `ApiError` `domain.reason` envelope (`errors.py`), never storing exception text, and `checked_enum` plus a migration for new enum values. Tests use real Postgres and inject fake executors into `process_next_job`; `test_restart.py` runs a real server with the worker on and expects research to succeed.

Risks to plan for: approval is not linked to a run, a manual PATCH can reach `awaiting_approval` without evidence, and model output may contain NUL characters.

## Confluence Context

None.

## Sprint Context

None.

## Developer Profile Applied

## Prior Art

## Gap Analysis

### Questions Asked & Answered

## Assumptions under --auto

- Assumed under --auto: Sources come from OpenRouter web search; only URLs it returns as citations count as verifiable, any claim without one is marked unverified, and the server never fetches model-supplied URLs.
- Assumed under --auto: The model, timeout, max output tokens and max search results are settings with bounded defaults; the default model id is checked against OpenRouter's public model list at build time.
- Assumed under --auto: Only the research stage uses the real agent; without OPENROUTER_API_KEY a research run fails with a clear error code and no placeholder is presented as research, while other stages keep the stub and tests inject a fake model transport.
- Assumed under --auto: A version of the evidence is one run: each run stores its own report artifact with a schema version inside, and approved research is not re-runnable.
- Assumed under --auto: The input is the venture name and description only, snapshotted into the report.
- Assumed under --auto: A minimal web flow is in scope: open a venture by id, launch research, see the real run status, read the report with its links, and approve or reject through the API.
- Assumed under --auto: Research cannot be approved, by any path, without a report from a succeeded run.
- Assumed under --auto: Use is local only with no authentication, and permanent provider errors such as a missing or rejected key are not retried.
