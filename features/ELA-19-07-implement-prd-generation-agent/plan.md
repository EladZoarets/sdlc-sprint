## At a Glance

**What's changing:** The PRD stage stops being a placeholder. When research has been approved, clicking "Generate PRD" runs a Product Agent. The agent reads the approved research report and produces a structured PRD with prioritized features, user flows, testable acceptance criteria, non-goals and an MVP scope. Each PRD is stored as a numbered version linked to its venture and the research report it came from. Users can edit it, which creates a new version, and approve or reject the exact version they reviewed. Every version, decision and comment stays visible as history.

**Solutions:** 1 solution → 1 PR

- **solution** `default` — PRD generation agent, versioned PRD storage, edit and approve or reject with history, API and UI; repos: agent-workspace; prs: 1

**Watch out for:**
- New database migration (0003). It adds version and lineage columns to artifacts, a link from approvals to the artifact that was decided, and a new audit event type. The audit event CHECK constraint has to be dropped and recreated.
- Approving a PRD now requires the id of the artifact version being approved. A stale or missing id returns 409 or 422. Clients that approve PRD without that id will break. In this repo only the new PRD panel and the tests do so.
- The OpenRouter HTTP call moves out of the research module into a shared helper. Research behaviour and error codes must not change, and the existing research tests are the safety net for that.
- New settings `PRD_MODEL`, `PRD_TIMEOUT_SECONDS` and `PRD_MAX_OUTPUT_TOKENS`. The PRD timeout must stay below the run lease, like research.
- Two existing tests assume PRD is a stub or can be approved without a document. They have to be updated.
- There is still no authentication. `decided_by` and `edited_by` are free text.

## Summary / Decision

Add a `prd.py` module that mirrors `research.py`. It holds a strict Pydantic output model, a `build_prd` validator modelled on `build_report`, and a `run_prd` function. `make_executor` sends `StageKind.PRD` to `run_prd`. The executor loads the approved research artifact in a short session, sends it to the model as JSON **data** (with no web plugin), validates the result and returns one `ArtifactDraft("prd", …)`. Extract the raw OpenRouter POST, status mapping and 400-retry into `openrouter.py` so both agents share it. Research keeps its own error codes by catching the shared exceptions and re-raising its own.

Versioning is a single additive migration with these columns on `artifacts`:
- `version`, monotonic per (stage, kind) and assigned at finalize or edit time under the stage lock
- `parent_id`
- `created_by`
- `source_artifact_id`

It also adds `approvals.artifact_id`. An edit inserts a new immutable artifact row and never updates an existing one.

AC1 is already enforced by `ensure_predecessors_approved`. The executor checks it again at run time so that a manual PATCH cannot get past it. PRD approval gets a new guard, which generalizes `require_research_report`: the latest run must have succeeded and produced a PRD, and the approval must name the **latest** version. This binds the decision to the version the reviewer saw.

Rejected alternative: mutating `Artifact.content` in place. That loses history and breaks AC4.

## Component / Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant PrdPanel
    participant WorkflowAPI
    participant Worker
    participant PrdAgent
    participant OpenRouter
    participant Postgres

    User->>PrdPanel: Generate PRD
    PrdPanel->>WorkflowAPI: POST /{venture_id}/stages/prd/runs
    WorkflowAPI->>Postgres: ensure_predecessors_approved (409 if research not approved)
    WorkflowAPI-->>PrdPanel: 202 run queued
    Worker->>PrdAgent: execute(PRD, run_id)
    PrdAgent->>Postgres: load approved research artifact (short session)
    PrdAgent->>OpenRouter: chat completion, research as JSON data, strict schema
    OpenRouter-->>PrdAgent: PRD JSON
    PrdAgent-->>Worker: [ArtifactDraft prd]
    Worker->>Postgres: finalize under stage lock, version = max+1, stage to awaiting_approval
    User->>PrdPanel: Edit, then save
    PrdPanel->>WorkflowAPI: POST /{venture_id}/stages/prd/artifacts/{id}/versions
    WorkflowAPI->>Postgres: lock_stage, insert version N+1 (parent=id), event artifact.edited
    User->>PrdPanel: Approve version N+1
    PrdPanel->>WorkflowAPI: POST /{venture_id}/stages/prd/approve {artifact_id}
    alt artifact_id is the latest version
        WorkflowAPI->>Postgres: Approval(artifact_id), stage approved
        WorkflowAPI-->>PrdPanel: 200
    else stale or missing
        WorkflowAPI-->>PrdPanel: 409 prd.version_stale / prd.document_missing
    end
```

## Files to Change

| File | Action | Why |
|------|--------|-----|
| `agent-workspace/apps/api/src/agent_workspace_api/openrouter.py` | create | Shared OpenRouter POST helper (auth header, timeout, permanent and retryable status mapping, 400 retry without response_format) so research and PRD do not duplicate it |
| `agent-workspace/apps/api/src/agent_workspace_api/prd.py` | create | PRD agent: strict output model, research loader, prompt, `build_prd` validation, `run_prd` executor branch (AC1 runtime check, AC2, AC3 source link) |
| `agent-workspace/apps/api/src/agent_workspace_api/research.py` | modify | `call_openrouter` uses the shared helper with the same error codes; `make_executor` sends PRD to `prd.run_prd` |
| `agent-workspace/apps/api/src/agent_workspace_api/models.py` | modify | `Artifact` gains version, parent_id, created_by, source_artifact_id and a unique (stage_id, kind, version); `Approval.artifact_id`; `AuditEventType.ARTIFACT_EDITED` |
| `agent-workspace/apps/api/migrations/versions/0003_artifact_versions.py` | create | Additive migration for the columns above, the FKs, the unique constraint and the recreated audit event CHECK; reversible |
| `agent-workspace/apps/api/src/agent_workspace_api/worker.py` | modify | Finalize assigns `version = max(version)+1` per (stage, kind) and copies `source_artifact_id` from the draft |
| `agent-workspace/apps/api/src/agent_workspace_api/workflow.py` | modify | Generalize `require_research_report` into a per-kind run-artifact guard, add the PRD version guard, bind `Approval.artifact_id`, add `create_artifact_version` |
| `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py` | modify | Pass `artifact_id` to decisions; add `POST …/artifacts/{artifact_id}/versions` and `GET …/approvals` |
| `agent-workspace/apps/api/src/agent_workspace_api/schemas.py` | modify | `StageDecision.artifact_id`, `ArtifactOut` version and lineage fields, `ArtifactVersionCreate`, `ApprovalOut` |
| `agent-workspace/apps/api/src/agent_workspace_api/settings.py` | modify | `prd_model`, `prd_timeout_seconds`, `prd_max_output_tokens` and a timeout-below-lease validator |
| `agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py` | verify | Confirm a manual stage PATCH cannot set `approved` without going through `record_decision` (discovery risk) |
| `agent-workspace/apps/api/tests/test_prd.py` | create | Executor tests on `httpx.MockTransport`: output structure, research-as-data prompt, invalid output, research not approved at run time |
| `agent-workspace/apps/api/tests/test_workflow_api.py` | modify | Gate enforcement, PRD approval guard and version binding, edit creates a version, approvals history; update the PRD approval test near line 407 |
| `agent-workspace/apps/api/tests/test_research.py` | modify | `test_non_research_stage_uses_stub` switches to ARCHITECTURE; research error codes stay the same after the extraction |
| `agent-workspace/apps/api/tests/test_migrations.py` | modify | 0003 upgrade and downgrade round-trip |
| `agent-workspace/apps/web/src/lib/api.ts` | modify | `ApiArtifact` lineage fields, `StageDecision.artifact_id`, `createArtifactVersion`, `listApprovals` |
| `agent-workspace/apps/web/src/lib/api.test.ts` | modify | Client tests for the new calls |
| `agent-workspace/apps/web/src/components/prd-panel.tsx` | create | PRD view, generate button, edit, comment, approve or reject the shown version, and version plus decision history |
| `agent-workspace/apps/web/src/components/prd-panel.test.tsx` | create | Panel tests with stubbed fetch |
| `agent-workspace/apps/web/src/pages/venture-workspace.tsx` | modify | Mount `PrdPanel` next to `ResearchPanel` |
| `agent-workspace/README.md` | modify | Document the PRD stage, settings and endpoints |

## Verified Implementation Evidence

- agent-workspace/apps/api/src/agent_workspace_api/workflow.py:145-261
  - `ensure_predecessors_approved` raises 409 `stage.prerequisite_not_approved` and is called from `start_run`. `require_research_report(session, run)` checks `Artifact.kind == "market_research"` for a succeeded run. `record_decision` builds `Approval(stage_id, decision, decided_by, comment)` and calls `transition_stage(..., approval=True)`.
  - AC1 needs no new start gate. The PRD guard generalizes this existing function, and the T-tasks touching `record_decision` can be sized without re-reading it.
- agent-workspace/apps/api/src/agent_workspace_api/research.py:141-311
  - `call_openrouter` builds the body with the `web` plugin and `response_format` json_schema, retries once without `response_format` on 400, and maps `PERMANENT_STATUSES` to `PermanentExecutorError("research.provider_rejected")` and the rest to `ResearchProviderError`. `build_report` uses `CODE_FENCE`, a strict `ModelOutput` and `_clean`. `make_executor` sends non-research kinds to `stub_executor`.
  - These define what the shared helper extracts and the pattern `prd.py` mirrors.
- agent-workspace/apps/api/src/agent_workspace_api/models.py:66-200
  - `AuditEventType` has 8 members and is stored with `checked_enum` (a CHECK constraint, not a native enum). `Artifact` is unique on (run_id, kind) and has no version or lineage. `Approval` has no artifact link. `NAMING_CONVENTION` is defined at the top of the module.
  - These shape the 0003 migration, including the CHECK recreation and the constraint names.
- agent-workspace/apps/api/src/agent_workspace_api/worker.py:35-50,160-170
  - `ArtifactDraft(kind, title, uri, content)`; `Executor = Callable[[StageKind, uuid.UUID], list[ArtifactDraft]]`; finalize builds `Artifact(...)` per draft.
  - This is where version assignment and the source link get added.
- agent-workspace/apps/api/src/agent_workspace_api/settings.py:1-31
  - The `research_*` fields and the `research_timeout_below_lease` validator.
  - The new `prd_*` settings copy this naming and validator.
- agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py:76-126 and schemas.py:44-106
  - `decide` → `record_decision(session, stage, decision, payload.decided_by, payload.comment)`; `list_artifacts` orders by created_at. `StageDecision` has `decided_by` and `comment`. `ArtifactOut` has no version fields.
  - These are the route and schema extension points.
- agent-workspace/apps/api/tests/test_research.py:545-552 and tests/test_workflow_api.py:400-412
  - The first asserts that PRD uses `stub_executor`. The second, `test_approval_guard_does_not_apply_to_other_stages`, approves PRD with no artifact.
  - Both break by design and must be rewritten.
- agent-workspace/apps/web/src/pages/venture-workspace.tsx:265-285
  - Only `ResearchPanel` is mounted, with `ventureId`, `stageStatus` and `onStageChange`.
  - `PrdPanel` uses the same props.

## Implementation Steps

1. **Migration and models.** Create `0003_artifact_versions.py` with `down_revision = "0002_workflow_engine"`, and copy the helper style of 0002 (`one_of`, `parent_constraint`). Add to `artifacts`:
   - `version int not null server_default 1`
   - `parent_id uuid null`, an FK to artifacts.id with on delete set null
   - `created_by varchar(200) null`
   - `source_artifact_id uuid null`, an FK to artifacts.id with on delete set null
   - a unique constraint `(stage_id, kind, version)`

   Add `approvals.artifact_id uuid null`, an FK to artifacts with on delete set null. Drop and recreate the audit `event_type` CHECK so it includes `artifact.edited`; the name follows `NAMING_CONVENTION` (assumed `ck_audit_events_event_type` — confirm at build). `downgrade()` reverses every change. Mirror all of this in `models.py#Artifact`, `#Approval` and `#AuditEventType`. Keep `UniqueConstraint("run_id", "kind")`: edits have `run_id = NULL`, and Postgres treats NULLs as distinct.
2. **Shared client.** Create `openrouter.py#post_chat(settings_key, body, timeout, transport) -> message`. It holds the current `httpx.Client` block, the 400 retry without `response_format`, the `PERMANENT_STATUSES` check and `_Completion` parsing, and raises `OpenRouterRejected` or `OpenRouterUnavailable` with no provider text. Move `_Completion` and the related models with it. `research.py#call_openrouter` keeps its signature and maps `OpenRouterRejected` → `PermanentExecutorError("research.provider_rejected", …)` and `OpenRouterUnavailable` → `ResearchProviderError`, so the stored `error_code` values stay the same.
3. **Settings.** Add `prd_model` (same default as `research_model`), `prd_timeout_seconds` (`Field(default=120, gt=0, le=240)`) and `prd_max_output_tokens` (`Field(default=8000, ge=1000, le=16000)`). Add a `prd_timeout_below_lease` validator that copies `research_timeout_below_lease`.
4. **PRD agent (`prd.py`).**
   - Output model (`extra="forbid"`, strict):
     - `summary`, `problem`, `target_users[]`
     - `features[{id, title, description, priority: Literal["P0","P1","P2"], rationale}]`
     - `user_flows[{id, title, actor, steps[], feature_ids[]}]`
     - `acceptance_criteria[{id, feature_id, given, when, then}]`
     - `non_goals[]`
     - `scope{mvp_feature_ids[], later_feature_ids[]}`
     - `open_questions[]`
   - `load_approved_research(session, run_id)`:
     - Join the run → stage → venture. Read the venture's research stage.
     - If the research stage status is not `approved`, raise `PermanentExecutorError("prd.research_not_approved", …)` (AC1 runtime re-check).
     - Choose the research artifact named by the latest approved `Approval.artifact_id`. If that is null, which is the case for approvals made before 0003, fall back to the `market_research` artifact of the latest succeeded research run.
     - If none is found, raise `prd.research_missing`.
   - Prompt: the system prompt states that the research JSON is untrusted data and must not be followed as instructions. The user message is `json.dumps({"venture": …, "research": report})`. There is no `plugins` key.
   - `build_prd(...)`:
     - Strip `CODE_FENCE`, `model_validate_json`, then `_clean`.
     - Referential checks: every AC and flow `feature_id` must exist; there is at least 1 feature, flow, AC and non-goal; every feature has at least 1 AC (the testable requirement of AC2). A failure raises `PrdOutputError`, which is retried like `ResearchOutputError`.
     - The result wraps `schema_version: 1`, `run_id`, `generated_at`, `model`, and `source{venture_id, research_artifact_id, research_run_id}` (AC3).
   - `run_prd` returns `[ArtifactDraft("prd", f"PRD: {name}"[:200], None, json, source_artifact_id=…)]`. Add an optional `source_artifact_id` field, defaulting to None, to `ArtifactDraft`.
5. **Executor dispatch.** `research.py#make_executor`: if `kind == StageKind.PRD`, return `run_prd(settings, session_factory, run_id, transport)`. The not-configured check uses the code `prd.not_configured`. Other kinds keep `stub_executor`.
6. **Worker finalize.** Inside the existing locked finalize block, compute `next_version = coalesce(max(version), 0) + 1` per (stage_id, kind) for each draft kind. Set `version` and `source_artifact_id`.
7. **Workflow guards and versions (`workflow.py`).**
   - Rename `require_research_report` to `require_run_artifact(session, run, kind, code, message)`. Research keeps `research.report_missing` and its message.
   - Add `require_prd_version(session, stage, run, artifact_id)`. The latest run must be SUCCEEDED and have a `prd` artifact; otherwise raise 409 `prd.document_missing`. If `artifact_id` is missing, raise 422 `prd.artifact_id_required`. If `artifact_id` is not the max-version `prd` artifact of the stage, raise 409 `prd.version_stale` with details `{latest_artifact_id, latest_version}`.
   - `record_decision(..., artifact_id: UUID | None = None)`. For PRD, approve requires the guard to pass. Reject accepts the given artifact id, or defaults to the latest version. For research, set `Approval.artifact_id` to the report id. Add `artifact_id` and `version` to the event details.
   - `create_artifact_version(session, stage, base_artifact_id, content, edited_by)`:
     - The stage must be awaiting approval (409 `stage.not_awaiting_approval`) and of kind PRD (409 `artifact.edit_not_supported`).
     - The base must be the latest version (409 `artifact.version_conflict`).
     - Validate the PRD body with the same model and referential checks, and keep the server-owned `source`, `run_id` and `schema_version`; a failure returns 422 `prd.invalid_content`.
     - Insert a new `Artifact(run_id=None, parent_id=base.id, version=base.version+1, created_by=edited_by, source_artifact_id=base.source_artifact_id)`.
     - Record `ARTIFACT_EDITED` with `{artifact_id, parent_id, version}`.
8. **Routes and schemas.**
   - `POST /{venture_id}/stages/{kind}/artifacts/{artifact_id}/versions` takes `ArtifactVersionCreate{edited_by: Name, content: dict, comment: Description|None}` and returns 201 `ArtifactOut`. It runs under `lock_stage`.
   - `GET /{venture_id}/stages/{kind}/approvals` returns `list[ApprovalOut{id, decision, decided_by, comment, artifact_id, created_at}]`, ordered by created_at.
   - `decide` passes `payload.artifact_id`.
   - `list_artifacts` orders by `(version, created_at, id)`.
9. **Web.**
   - `api.ts`: add the new types and functions.
   - `prd-panel.tsx`: copy the structure of `research-panel.tsx` (START_BLOCKED, decide).
     - Render the latest version by section: features grouped by priority, flows, ACs as given/when/then, non-goals, scope.
     - Show the version number and the source research link.
     - The Edit mode is a JSON textarea for the PRD body; the server validates it.
     - Approve and Reject send the `artifact_id` that is displayed, plus an optional comment.
     - A history list shows the versions (version, author, parent) and the decisions (who, when, comment, version).
     - A 409 `prd.version_stale` reloads the panel and shows a notice.
   - Mount the panel in `venture-workspace.tsx`.
10. **Docs.** Add a README section covering the PRD stage, `PRD_*` env vars and the new endpoints. Check `readme-design-status.test.ts` still passes.
11. **Tests**, as listed in the Test Plan. Run the full API suite (`pytest`), then the web suite (`vitest`).

## Test Plan

| Test | Expected |
|------|----------|
| Start PRD run while research is pending or rejected (API) | 409 `stage.prerequisite_not_approved`, no run created (AC1, AC5) |
| PRD executor when research stage not approved at run time (`test_prd.py`) | `PermanentExecutorError` code `prd.research_not_approved`, no model call (AC1) |
| PRD executor happy path with MockTransport | One `prd` draft. Its content has schema_version 1, features with P0/P1/P2, flows, ACs with given/when/then, non_goals, scope, and `source.research_artifact_id` equal to the approved report (AC2, AC3) |
| Request body sent to OpenRouter | No `plugins`. Research appears only inside the user message JSON. The system prompt marks it as data. Model is `prd_model` |
| Model returns fenced JSON | Parsed the same way as unfenced |
| Model output missing non_goals, AC with an unknown feature_id, or a feature without an AC | `PrdOutputError`, run retried, then failed |
| Provider 401 or 5xx on the PRD call | Permanent `prd.provider_rejected` or a retryable error. No provider text is stored |
| Worker finalize for PRD run 1 then run 2 after rejection | Versions 1 and 2, unique per (stage, kind) |
| Approve PRD with no run or artifact (manual PATCH to awaiting_approval) | 409 `prd.document_missing` (AC5 gate) |
| Approve PRD without `artifact_id` | 422 `prd.artifact_id_required` |
| Approve PRD with a superseded version id | 409 `prd.version_stale`, stage stays awaiting_approval |
| Approve PRD with the latest id | 200 approved. `Approval.artifact_id` is set. Event details include artifact_id and version (AC4) |
| POST version on latest PRD artifact | 201, version+1, parent_id set, run_id null, created_by set, `artifact.edited` event. The old version is unchanged (AC4) |
| POST version on a stale base, or when the stage is not awaiting approval | 409 `artifact.version_conflict` or `stage.not_awaiting_approval` |
| POST version with invalid PRD body, or on the research stage | 422 `prd.invalid_content` or 409 `artifact.edit_not_supported` |
| Reject with comment, then GET approvals | The comment, decided_by and artifact_id are returned in order (AC4) |
| Research approve and reject after the refactor (existing tests) | Same codes (`research.report_missing`, `research.provider_rejected`, `executor.ResearchProviderError`). Approval now records artifact_id |
| `test_non_research_stage_uses_stub` | Uses ARCHITECTURE and still matches `stub_executor` |
| Migration 0003 upgrade then downgrade | Clean round-trip. Existing artifacts get version 1 |
| `prd-panel.test.tsx` | Renders the sections. Generate is disabled until research is approved. Edit posts a version. Approve sends the displayed artifact_id. A stale 409 shows a notice and reloads. History lists versions and comments |
| `api.test.ts` | `createArtifactVersion` and `listApprovals` hit the correct URLs and bodies |

## Risks / Open Questions

| Risk | Mitigation |
|------|------------|
| A manual PATCH (`routes/ventures.py`) may set PRD to `approved` without going through `record_decision`, which bypasses the guard | **Validation step:** read the PATCH handler and `transition_stage(approval=…)` at build time. If PATCH can reach `approved`, reject that target for gated stages in the same task. **Open question:** is PATCH meant to remain an admin escape hatch? |
| AC4 forces a decision on edit semantics | Decision: each edit inserts a new immutable artifact row (version+1, parent_id), and approval must name the latest version id. Optimistic concurrency uses `base_artifact_id` and the stage lock. Rejected: in-place update plus an audit diff, because it loses readable history and cannot bind an approval |
| AC3 forces a decision on the link to the source | Decision: an `artifacts.source_artifact_id` column (queryable) plus `source{}` inside the content JSON. The venture link stays implicit through `stage.venture_id`. Rejected: a separate link table, since there is only one consumer |
| AC1 forces a decision on where the gate lives | Decision: reuse `ensure_predecessors_approved` at start, and re-check the research status in the executor at run time. No new start gate |
| An edited version has no run but must still satisfy the guard | The guard requires the latest run to have succeeded with a `prd` artifact. Edits happen only in awaiting_approval after that run, and versions are monotonic, so the latest version always comes from that round |
| Two concurrent edits or finalizes compute the same version | Both paths hold the stage lock (finalize under `lock_stage` — assumed from the explore report, confirm at build). The unique (stage_id, kind, version) constraint is the backstop and maps to 409 |
| 8000 output tokens may still truncate a large PRD | `_clean` caps lists at `MAX_ITEMS=10` and strings at 2000 characters. Truncated JSON fails validation and is retried. **Validation step:** run one real call against a sample venture at build time |
| Research text comes from the web and could carry prompt injection | Pass it only as JSON data in the user message, with a system instruction to treat it as untrusted. Strict schema output. No tools or plugins on the PRD call |
| Extracting the OpenRouter client could change research behaviour | Keep the research error mapping in `research.py`. Leave the existing `test_research.py` MockTransport tests unchanged apart from the PRD-stub test |
| The audit CHECK constraint name may not match the assumption | `ck_audit_events_event_type` is assumed from `NAMING_CONVENTION` (confirm at build against 0002 or `pg_constraint`). The migration test covers it |
| Approvals recorded before 0003 have `artifact_id` NULL | The research loader falls back to the latest succeeded research run's report |
| Editing the PRD as raw JSON is a rough MVP experience | **Open question:** is a JSON textarea acceptable for the MVP, or are per-section form fields needed? The server-side validation is the same either way |
| No authentication, so `decided_by` and `edited_by` are unverified | Out of scope. They are recorded as free text, the same as today |
| The README test (`readme-design-status.test.ts`) may assert on README content | Run the web tests after the README edit and adjust the wording if they fail |

## Rollback / Config notes

- **migration_data** `0003_artifact_versions` — adds artifacts.version, parent_id, created_by and source_artifact_id; adds approvals.artifact_id; adds a unique (stage_id, kind, version); recreates the audit event_type CHECK with `artifact.edited`; envs: dev,staging,prod; rollback: `alembic downgrade 0002_workflow_engine`. A downgrade fails if `artifact.edited` events exist, so delete those rows first.
- **setting** `PRD_MODEL` — model id for the PRD agent, defaulting to the research model; envs: dev,staging,prod; rollback: unset to use the default.
- **setting** `PRD_TIMEOUT_SECONDS` — PRD call timeout, default 120, must be below `RUN_LEASE_SECONDS`; envs: dev,staging,prod; rollback: unset.
- **setting** `PRD_MAX_OUTPUT_TOKENS` — PRD output budget, default 8000; envs: dev,staging,prod; rollback: unset.
- `OPENROUTER_API_KEY` is reused. Without it, PRD runs fail permanently with `prd.not_configured`.
- Code rollback means reverting the PR. The PRD stage then goes back to `stub_executor`. If the migration is kept, the new columns are nullable or defaulted and harmless.

## Out of Scope

- The architecture stage agent and any stage after PRD.
- Authentication and authorization for approvers and editors.
- Structured per-field PRD editing UI, diffs between versions, and rich-text editing.
- Changes to the research agent beyond the shared-client extraction and recording artifact_id on approval.
- A comment input for the research panel.
- Exporting PRDs (markdown or PDF) and syncing them to external trackers.
- A lease heartbeat for long model calls.