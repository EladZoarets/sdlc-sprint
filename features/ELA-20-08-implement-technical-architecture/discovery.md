---
feature_id: ELA-20-08-implement-technical-architecture
generated_at: '2026-12-12T18:25:32.222085+00:00'
discovery_version: 1
questions_asked: 0
questions_answered: 0
---

## Synthesis for Architect

Build a runnable Architect Agent that turns the approved PRD into a validated, persisted architecture document with repository bootstrap instructions, reusing the existing OpenRouter client, worker, version model and gated workflow, apparently with no migration. Generalise the research executor, approved-PRD loading, edit validation and the PRD panel shell rather than duplicating them. The key constraint is the approval gate: an architecture must not be approvable without a valid document, and SDLC execution must require an approval bound to that document, which current code does not enforce (including already-approved placeholder architectures). Watch for truncation, because the existing output cleaner caps lists at 10 items and text at 2000 characters, and treat PRD text as untrusted data since it derives from web results. No questions were put to the developer; the decisions below were assumed under --auto and remain unconfirmed.

## Codebase Context

API paths are under `apps/api/src/agent_workspace_api/`, web paths under `apps/web/src/`.

- `openrouter.py` — `api_key`, `post_chat`, `clean` to reuse (47-93); `clean` caps lists and text (16-17)
- `worker.py` — leases, retries, versioning and gated transition (118-200)
- `models.py` — `version`, `parent_id`, `source_artifact_id` fields (141-168)
- `routes/workflow.py` — version guard hardcodes PRD and architecture binds no artifact (209-242, 265-275); editing is PRD-only (307-358)
- `research.py` — `make_executor` (223-254) to move out and extend to architecture
- `prd.py` — approved-input loading (105-153) and `edit_document` (236-245); read the PRD's `Approval.artifact_id`, no legacy fallback
- `settings.py` — model settings (28-40)
- `prd-panel.tsx` — run, poll, version, edit and decision shell (245-522) and History (188-235) to extract
- `venture-workspace.tsx` — panel wiring (284-292)
- Tests expected to break: `test_research.py:545-552`, `test_workflow_api.py:512-523` (helper 112-121), `pages/venture-workspace.test.tsx:37`

Gaps to fill: no architecture schema, prompt or renderer; a manual PATCH to `awaiting_approval` allows approving nothing; `approved` is terminal; README line 90 and API tables need updating.

Risks: 16000 max output tokens and a timeout of at most 240 s with no lease heartbeat; cost figures come from model memory.

## Confluence Context

None — no Confluence context was supplied.

## Sprint Context

## Developer Profile Applied

## Prior Art

## Gap Analysis

### Questions Asked & Answered

## Assumptions under --auto

- Assumed under --auto: The architecture document is strict JSON with all eight AC1 areas required, at least one rejected alternative per major choice, risks with mitigations, and a monthly USD low/high cost per component labelled as an unverified estimate.
- Assumed under --auto: Repository bootstrap instructions are ordered steps and a file tree inside the same artifact; nothing is executed.
- Assumed under --auto: The model recommends the stack; there are no user constraints in this story.
- Assumed under --auto: Editing, versioning, history and version-bound approval work the same way as for the PRD; architecture cannot be approved without a valid document from a succeeded run.
- Assumed under --auto: The architecture run requires the approved PRD version and re-checks it at run time; SDLC execution requires an approval bound to an architecture document.
- Assumed under --auto: A separate architecture model setting defaults to the PRD default, with 16000 output tokens and a 240 second timeout; no web search; tests use a stubbed transport.
- Assumed under --auto: Reopening an approved architecture is out of scope.
