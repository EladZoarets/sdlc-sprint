---
feature_id: ELA-23-11-execute-automated-idea-to-staging
generated_at: '2026-12-12T21:27:17.103018+00:00'
discovery_version: 1
questions_asked: 0
questions_answered: 0
---

## Synthesis for Architect

Build a repeatable, API-driven E2E test in `agent-workspace` that covers idea intake through staging, asserting only on evidence from public GET endpoints, with a JSON and Markdown report that marks each step `mock` or `live` and `passed`, `failed` or `not_verified`. Mock mode uses a merged fake process runner plus `MockTransport`, steps the worker, runs in CI, and proves orchestration only. Live mode is a separate script outside pytest behind an explicit flag; implement it, but never run it without the user's explicit approval, since it spends money, creates GitHub repos and builds untrusted code. Recording OpenRouter cost per run is a small required product change, and unknown cost is reported as unavailable. Fake URLs and PRs are never presented as real links.

## Codebase Context

Paths are relative to `agent-workspace`; A = `apps/api/src/agent_workspace_api`, T = `apps/api/tests`, W = `apps/web`.

- `A/routes/workflow.py` - stage runs, approvals and evidence GETs (runs, artifacts, approvals, events, sdlc-execution, run-monitor)
- `A/routes/ventures.py` - idea intake (`POST /ventures`)
- `A/sdlc_runtime.py` - `ProcessRunner`, the injection point for claude, gh, git and docker
- `A/worker.py` - `process_next_job`, used to step the worker in the test
- `A/openrouter.py` - usage and cost not recorded today
- `A/sdlc.py` - SDLC cost from claude result events, `None` if unreported
- `A/settings.py` - loads `.env` from cwd; mock mode must use `_env_file=None` and clear keys
- `T/conftest.py` - real Postgres with TRUNCATE; live mode must never use this database
- `T/test_sdlc.py`, `T/test_staging.py` - two fake runners to merge
- `W/src/routes.test.tsx` - existing navigation and RTL-character coverage to extend

## Confluence Context

None.

## Sprint Context

None.

## Developer Profile Applied

## Prior Art

## Gap Analysis

### Auto-Closed Gaps

- Stage flow: research, PRD and architecture use run then approve; SDLC and staging self-approve → [source: Explore]
- E2E test location (`T/e2e/test_idea_to_staging.py`) and CI execution under `npm test` → [source: Explore]
- Duration comes from `runs.started_at`/`finished_at`; manual interventions are derived from approvals and api-actor audit events, as no counter exists → [source: Explore]
- UI checks extend jsdom route tests for all screens, labelled as not a real browser (no Playwright dependency) → [source: Explore]
- Live mode runs against a running API, pauses at approvals for the human, and verifies PR and staging links itself → [source: Explore]
- SDLC has never been verified against real claude, gh or Linear; unexercised steps stay `not_verified` → [source: Explore]

### Questions Asked & Answered

## Assumptions under --auto

- Assumed under --auto: Mock-mode E2E runs in CI; live mode is opt-in and is not run without the user's approval
- Assumed under --auto: OpenRouter cost is recorded per run; unknown costs are reported as unavailable
- Assumed under --auto: UI checks extend the jsdom tests and are labelled as not a real browser
