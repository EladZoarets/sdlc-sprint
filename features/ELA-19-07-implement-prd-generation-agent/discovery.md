---
feature_id: ELA-19-07-implement-prd-generation-agent
generated_at: '2026-12-12T17:59:55.468449+00:00'
discovery_version: 1
questions_asked: 0
questions_answered: 0
---

## Synthesis for Architect

Build a PRD agent behind an explicit button that turns approved research into a structured, versioned PRD linked to its venture and research, which can be edited, approved and rejected with readable history. The research-approval gate for starting a run (AC1) already exists, but PRD approval does not require a PRD, so that guard is new work. The key constraint is version integrity: under --auto it is assumed that each edit creates an immutable version and approval binds to the exact version the user saw, while today `Artifact` has no version or source link and `Approval` records no artifact. Pass web-derived research text to the model as data, and keep tests on a stubbed transport. No questions were asked, so the choices listed below are assumptions rather than developer decisions.

## Codebase Context

All paths are under `agent-workspace/`.

- `apps/api/src/agent_workspace_api/workflow.py` — `ensure_predecessors_approved` already enforces the start gate (409 `stage.prerequisite_not_approved`); `record_decision` requires an artifact only for research
- `apps/api/src/agent_workspace_api/research.py` — `make_executor` sends PRD to the stub; `call_openrouter` is tied to the web plugin and research settings; `build_report` shows strict output validation
- `apps/api/src/agent_workspace_api/worker.py` — executor is `(kind, run_id) -> list[ArtifactDraft]`, one draft per kind per run; finalizes under the stage lock
- `apps/api/src/agent_workspace_api/models.py` — `Artifact` is unique on (run_id, kind) with no version, parent, author or source; `AuditEvent` types are CHECK-constrained
- `apps/api/src/agent_workspace_api/routes/workflow.py` — no edit route or approvals read; rejection comments are stored but never returned
- `apps/api/src/agent_workspace_api/settings.py` — OpenRouter key and `research_*` options; timeout stays below the lease
- `apps/api/migrations/versions/` — 0001 and 0002; new columns and event types need a migration
- `apps/web/src/lib/api.ts` — generic by stage kind; no edit, events or approvals client
- `apps/web/src/components/research-panel.tsx` — research only, no comment input
- `apps/web/src/pages/venture-workspace.tsx` — mounts only the research panel; other sections are fixtures

Patterns to follow: strict Pydantic output, `_clean`, `CODE_FENCE`, fixed error codes with no provider text, `lock_stage`, `record_event` and `ApiError`; extract a shared OpenRouter client and generalize `require_research_report`. Tests stub the model with `httpx.MockTransport`.

Risks to plan for: a manual PATCH in `routes/ventures.py` can lead to approval with no PRD, an edited version has no run but must still satisfy the guard, edits must take the stage lock, 4000 output tokens may truncate a PRD, and there is no authentication. Existing tests expected to change: `tests/test_research.py`, `tests/test_workflow_api.py`, `tests/test_migrations.py` (under `apps/api/`) and `apps/web/src/pages/venture-workspace.test.tsx`.

## Confluence Context

None.

## Sprint Context

None.

## Developer Profile Applied

## Prior Art

## Gap Analysis

### Questions Asked & Answered

## Assumptions under --auto

- Assumed under --auto: An edit creates a new immutable version; editing is allowed only while the PRD stage awaits approval; approval is bound to the exact version the user saw.
- Assumed under --auto: An approved PRD is not reopened in this story.
- Assumed under --auto: Regenerating after a rejection gives the model the latest rejection comment and the previous PRD.
- Assumed under --auto: PRD generation is started by an explicit button, never automatically on research approval.
- Assumed under --auto: A no_go or insufficient_evidence research result still allows a PRD, with a visible warning; unverified research claims are passed as assumptions.
- Assumed under --auto: The PRD is structured JSON rendered in the UI and edited through a JSON editor with server validation; features are must/should/could and each has at least one given/when/then acceptance criterion.
- Assumed under --auto: The PRD agent uses OpenRouter without web search, with its own bounded model, timeout and token settings; without a key the run fails with a clear code; tests use a stubbed transport.
- Assumed under --auto: A PRD cannot be approved by any path without a valid PRD; approval and rejection history is readable through the API and UI; there is no authentication.
