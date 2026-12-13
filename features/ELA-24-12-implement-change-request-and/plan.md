## At a Glance

**What's changing:** Once a venture is built and running on staging, a person can ask for a change in plain words. The app first writes a short change brief from what it already knows about the venture: the PRD, the architecture, the repos, the earlier pull requests and the Linear issues. A person approves the brief. The app then runs the existing build pipeline on just that change, opens a new pull request and redeploys staging. Each change records how long it took, what it cost, who approved it and what failed.

**Solutions:** 1 solution → 1 PR

- **solution** `default` — change requests, change-scoped delivery and redeploy, with metrics and UI; repos: agent-workspace; prs: 1

**Watch out for:**
- A database migration (`0007`) adds a `change_requests` table. It also replaces the one-execution-per-venture rule with "one first-delivery execution per venture, plus one per change". Existing rows keep `change_request_id = NULL`, so they stay valid. Downgrading deletes change data.
- The app never merges. A change is stacked on the previous delivery's open pull request. If someone merges that pull request while a change is running, the existing merge guard fails the change run with `sdlc.merged`.
- A failed redeploy still takes the old staging version down, because containers are replaced before the smoke test. A retry reuses the same SDLC execution and does not rebuild the code.
- The `change_request` stage is the only stage that can be reopened after it reaches `approved`. That move goes through a dedicated helper. `TRANSITIONS` and the manual PATCH path do not change.
- Three code paths currently assume one SDLC execution per venture: staging resolve, merge check and the run monitor. All three switch to "latest execution".

## Summary / Decision

Turn the placeholder `change_request` stage into a two-run flow and add one new module, `change_request.py`. It reuses the existing step machines and copies none of them. **Run 1** drafts a `change_brief` artifact with OpenRouter from the approved PRD and architecture plus the previous execution's repos, PRs and Linear issues. It mirrors `prd.py#run_prd` and `architecture.py#run_architecture`, and the stage stops at `awaiting_approval`. Approving the brief reopens the stage and auto-queues **Run 2**. Run 2 calls `sdlc.py#run_sdlc` with a change-specific `SdlcExecution`, then `staging.py#run_staging` for the same run. It finishes with a `change_report` artifact that carries metrics, and the stage goes straight to `approved`. The per-change state lives in one new `change_requests` table. `sdlc_executions` gains a nullable `change_request_id`. Change isolation means a new feature ID, freshly synced clones, empty `pr_urls`, a per-execution log directory, `target_branch` in the spec, and a Linear marker that cannot collide with the first delivery's marker. Rejected alternatives: a new stage kind (`list(StageKind)` order drives `workflow.py#ensure_predecessors_approved`, which would gate on it) and a copy of the SDLC or staging flows (the constraints forbid it).

## Component / Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant Web as WebApp
    participant API as RoutesWorkflow
    participant Worker
    participant CR as ChangeRequestExecutor
    participant SDLC as SdlcFlow
    participant STG as StagingFlow
    participant GH as GitHubAndPlugin

    User->>Web: Submit change text
    Web->>API: POST /api/ventures/{id}/change-requests
    API->>API: ensure predecessors approved, one active change, reopen stage, start_run
    API-->>Web: 201 change request + run
    Worker->>CR: execute(change_request, run1)
    CR->>CR: OpenRouter drafts change_brief (PRD, architecture, PRs, issues)
    CR-->>Worker: change_brief draft
    Worker->>Worker: stage -> awaiting_approval
    User->>API: POST /stages/change_request/approve
    API->>API: change status approved, reopen stage, start_run (run2)
    Worker->>CR: execute(change_request, run2)
    CR->>SDLC: run_sdlc(change_request_id)
    SDLC->>GH: fetch/reset clones, push spec (target_branch), plan --auto, run --no-merge, review
    SDLC-->>CR: completed (pending polls in between)
    CR->>STG: run_staging(run2)
    STG->>GH: resolve the only open PR of the latest execution, build, smoke
    STG-->>CR: staging_url, smoke_test
    CR-->>Worker: staging drafts + change_report
    Worker->>Worker: stage -> approved
```

## Files to Change

| File | Action | Why |
|------|--------|-----|
| `agent-workspace/apps/api/src/agent_workspace_api/models.py` | modify | Add the `ChangeRequestStatus` enum and the `ChangeRequest` model. Replace `SdlcExecution`'s `UniqueConstraint("venture_id")` with a partial unique index and add a nullable `change_request_id`. |
| `agent-workspace/apps/api/migrations/versions/0007_change_requests.py` | create | Schema delta for AC1 and AC5 that keeps existing ventures valid. |
| `agent-workspace/apps/api/src/agent_workspace_api/change_request.py` | create | One executor for the two runs: draft the brief (AC2), then compose SDLC and staging (AC3), then the metrics report (AC5). No existing module owns this. |
| `agent-workspace/apps/api/src/agent_workspace_api/research.py` | modify | `make_executor` sends `StageKind.CHANGE_REQUEST` to the new executor instead of `stub_executor`. |
| `agent-workspace/apps/api/src/agent_workspace_api/workflow.py` | modify | Add a `reopen_change_stage` helper. `record_decision` requires a `change_brief` artifact to approve a change-request stage. |
| `agent-workspace/apps/api/src/agent_workspace_api/worker.py` | modify | Gate only the brief run for approval. Add `CHANGE_REQUEST` to the `cleans_up` tuple. |
| `agent-workspace/apps/api/src/agent_workspace_api/sdlc.py` | modify | Change-aware execution: feature ID, base branch, clone refresh, spec, log directory and Linear marker. Add `latest_execution`. |
| `agent-workspace/apps/api/src/agent_workspace_api/staging.py` | modify | `resolve` reads the latest execution. `stop` also covers deployments started by change-request runs. |
| `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py` | modify | Submit and list endpoints for change requests. Brief approval queues run 2. Cancel stops SDLC or staging for a change. `find_execution` returns the latest execution. |
| `agent-workspace/apps/api/src/agent_workspace_api/schemas.py` | modify | `ChangeRequestCreate`, `ChangeRequestOut` and `ChangeMetricsOut` DTOs. |
| `agent-workspace/apps/api/src/agent_workspace_api/prd.py` | verify | Reuse `approved_upstream` to load the approved PRD and architecture for the brief. |
| `agent-workspace/apps/api/src/agent_workspace_api/openrouter.py` | verify | Reuse `post_chat`, `api_key` and `record_run_cost` for the brief model call and its cost. |
| `agent-workspace/apps/web/src/lib/api.ts` | modify | `submitChangeRequest` and `listChangeRequests` client calls, plus their types. |
| `agent-workspace/apps/web/src/pages/venture-workspace.tsx` | modify | Change-request panel: submit form, brief approve/reject (reuses `approveStage`/`rejectStage`), change list with PR link, stacked note and metrics. |
| `agent-workspace/apps/web/src/components/run-monitor-panel.tsx` | verify | Already renders the latest SDLC execution and deployment from `/run-monitor`, so the change PR shows up with no code change. |
| `agent-workspace/apps/api/tests/test_change_request.py` | create | End-to-end flow tests for AC1–AC5 with every subprocess and HTTP call stubbed. |
| `agent-workspace/apps/api/tests/test_migrations.py` | modify | Upgrade with an existing execution row, plus a downgrade path for `0007`. |
| `agent-workspace/apps/api/tests/test_research.py` | modify | The `change_request` dispatch is no longer the placeholder. |
| `agent-workspace/apps/api/tests/test_workflow_api.py` | modify | Brief approval gate, reopen and cancel behaviour for `change_request`. |
| `agent-workspace/apps/api/tests/test_run_monitor.py` | modify | The monitor shows the latest (change) execution and logs from its log directory. |
| `agent-workspace/apps/api/tests/test_sdlc.py` | modify | Regression: the first-delivery execution keeps its feature ID, log path and marker. |
| `agent-workspace/apps/api/tests/test_staging.py` | modify | Regression for `stop`/`resolve` with a change deployment present. |
| `agent-workspace/apps/web/src/pages/venture-workspace.test.tsx` | modify | Submit form, brief approval and change list rendering. |
| `agent-workspace/apps/web/src/lib/api.test.ts` | modify | New client calls. |

## Verified Implementation Evidence

- agent-workspace/apps/api/src/agent_workspace_api/models.py:34-112,241-290
  - `StageKind` order ends with `CHANGE_REQUEST`. Statuses are checked varchar columns built by `checked_enum`. `SdlcExecution` has `UniqueConstraint("venture_id")` plus `feature_id`, `pr_urls`, `base_shas` and `linear_issues`. `StagingDeployment` is unique per `run_id`.
  - Why it matters: Tech Lead can size the model and migration task without re-reading. A new status enum needs no DDL beyond the CHECK.
- agent-workspace/apps/api/src/agent_workspace_api/workflow.py:30-56,150-240,313-345
  - `TRANSITIONS` makes `APPROVED` terminal. `STARTABLE` = pending/failed/rejected. `ensure_predecessors_approved` gates on all earlier `StageKind`s, so a change request already requires `sdlc_run` and `staging` to be approved. `start_run` and `record_decision` have per-kind branches (research uses `require_run_artifact`).
  - Why it matters: eligibility comes for free. The brief approval branch mirrors the research branch.
- agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:130-160,210-232,340-530,665-760
  - `_log_name` is `{phase}-{n}.jsonl` under `workspace_dir/logs`. `_Flow.provision` clones only when missing, then `commit_spec`, then records `base_shas`. `commit_spec` pushes `HEAD:main` from the sprint clone. `link_prompt` uses marker `vw-run:{venture_id}`. `_new_execution` derives `feature_id=VW-{int(short,16)}`. `run_sdlc` finds the row by joining Stage and Run. `check_for_merge` uses `scalar` by `venture_id`. `_TERMINAL_PHASES = (PAUSED, FAILED)`.
  - Why it matters: lists every change-isolation edit point for the SDLC task.
- agent-workspace/apps/api/src/agent_workspace_api/staging.py:146-165,336-372,568-586
  - `stop` filters runs on `Stage.kind == StageKind.STAGING`. `_Flow.resolve` looks up `SdlcExecution` by `venture_id`. `open_pull_request` requires a single open product PR. `_new_deployment` names containers per venture.
  - Why it matters: these are the three staging edits. Containers are shared per venture, so a redeploy replaces the old one.
- agent-workspace/apps/api/src/agent_workspace_api/worker.py:125-240 (grep)
  - `cleans_up = kind in (SDLC_RUN, STAGING)`. `gated = stage.kind in GATED_STAGES` decides `AWAITING_APPROVAL` vs `APPROVED` after `store_artifacts`.
  - Why it matters: per-run gating for the change stage is a one-line predicate change.
- agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py:137-175,222-280
  - `find_execution` uses `scalar` by venture. `cancel` schedules `check_for_merge`/`stop_staging` only for `SDLC_RUN`/`STAGING`. `get_run_monitor` shows one execution and the newest deployment.
  - Why it matters: these are the route edits.
- agent-workspace/apps/api/migrations/versions/0006_run_cost.py:1-24
  - Migration naming `000N_<name>.py`, with string `revision`/`down_revision`.
  - Why it matters: `0007_change_requests` revises `0006_run_cost`.

## Implementation Steps

1. **Model (`models.py`).** Add `ChangeRequestStatus(StrEnum)`: `drafting`, `approved`, `implementing`, `deploying`, `live`, `failed`, `cancelled`. Add `ChangeRequest(Entity)` with `__tablename__ = "change_requests"` and these columns:
   - `venture_id` FK (CASCADE)
   - `number` int (1..999)
   - `text` (`String(4000)`)
   - `status` (`checked_enum`)
   - `requested_by` (`String(200)`)
   - `base_branch` (`String(255)`, nullable)
   - `stacked` bool
   - `feature_id` (`String(32)`, nullable)
   - `live_at`, nullable
   - `error_code` and `error_message`, nullable
   
   Constraints: `UniqueConstraint("venture_id","number")` and a partial unique index `uq_change_requests_venture_id_active` on `venture_id` where status is in (`drafting`,`approved`,`implementing`,`deploying`). On `SdlcExecution`, remove `UniqueConstraint("venture_id")`. Add `change_request_id: Mapped[uuid.UUID | None]` (FK `change_requests.id`, CASCADE, unique), plus a partial unique index `uq_sdlc_executions_venture_id_initial` on `venture_id` where `change_request_id IS NULL`.
2. **Migration `0007_change_requests.py`.** It revises `0006_run_cost`. Create the table and its indexes, then add the column. Drop the old unique constraint by its real name (assumed `sdlc_executions_venture_id_key`; confirm at build from `0004_sdlc_executions.py` or the Base naming convention). Create the partial index. `downgrade()` deletes `sdlc_executions` rows where `change_request_id IS NOT NULL`, restores the unique constraint, drops the column and drops the table.
3. **`sdlc.py` change awareness.** Keep each edit gated on `row.change_request_id`, so first-delivery behaviour stays byte-identical:
   - **Lookup.** Add `latest_execution(db, venture_id)` (order by `created_at desc, id desc`, limit 1). Use it in `check_for_merge`.
   - **Signatures.** `run_sdlc(..., change_request_id: uuid.UUID | None = None)`. When it is set, look the row up by `SdlcExecution.change_request_id`. `_new_execution(..., change: ChangeRequest | None)` builds the feature ID as `f"VW-{int(short,16)}{change.number:03d}"` (letters-dash-digits, which the plugin requires per the `_new_execution` comment). `pr_urls=[]` and `base_shas={}` as today. Copy `service_repo`/`sprint_repo`/`workspace_dir` from the venture-derived values.
   - **Logs.** Add `_logs_dir(execution)`: `workspace_dir/logs` when `change_request_id` is None, else `workspace_dir/logs/<feature_id>`. Use it in `latest_log`, `_Flow.last_result` (the `log_name` read) and `_Flow.launch` (the log write).
   - **`_Flow.provision`, change rows only.**
     - Resolve the base: take the latest *completed* earlier execution, `gh pr view <product url> --json state,headRefName,mergedAt` for each of its product PRs.
       - Exactly one `OPEN` PR: base = its `headRefName` and `stacked=True`.
       - None open but one merged: base = `main`.
       - Otherwise raise `PermanentExecutorError("change_request.base_closed", ...)`.
     - Persist `base_branch`/`stacked`/`feature_id` on the change row.
     - Freshly sync the clones before `commit_spec`: `git fetch origin` plus `git reset --hard origin/main` in `sprint_dir`, and `git fetch origin` in `service_dir`.
   - **`commit_spec` for change rows.** Front matter adds `target_branch` when the base is not `main` (plugin 5.4.0 support for this is unverified: (assumed — confirm at build)). `acceptance_criteria` comes from the brief. The body contains:
     - the approved brief
     - "keep every existing test passing and add tests for the delta"
     - the stacked-PR note
     - the previous PR URLs
     - the fenced PRD/architecture as today
     
     `base_shas` are still recorded after the spec push (existing order).
   - **`link_prompt` marker.** `vw-change:{change_request_id}` for change rows. The first delivery's marker `vw-run:{venture_id}` would substring-match a `vw-run:{venture}:…` form, so the new marker must not start with it.
4. **`staging.py`.** `_Flow.resolve` uses `latest_execution`. In `stop`, change the filter to `Stage.kind.in_((StageKind.STAGING, StageKind.CHANGE_REQUEST))`. No other staging change. A deployment stays keyed by `run_id`.
5. **`change_request.py` (new).** Add `run_change_request(settings, session_factory, run_id, runner, transport)`. Load the venture's active `ChangeRequest`. If there is none, raise `PermanentExecutorError("change_request.none_active", …)`. Then act on its status:
   - **`drafting`.** Refuse when `openrouter.py#api_key` is missing, mirroring the research refusal in `research.py#make_executor`. Load the approved PRD and architecture via `prd.py#approved_upstream`. Load the previous execution's `service_repo`, `pr_urls` and `linear_issues`. Close the session, call `post_chat` with a JSON-schema prompt, then validate and clean the result (mirror `prd.py#run_prd`). Call `record_run_cost` and return `[ArtifactDraft("change_brief", …)]`. The brief fields are `title`, `summary`, `acceptance_criteria[]`, `affected_areas[]` and `regression_checks[]`.
   - **`approved` → `implementing`.** Call `sdlc.run_sdlc(..., change_request_id=cr.id)`. `ExecutorPending` propagates. On `PermanentExecutorError`, mark the change `failed` and re-raise. On return, set the status to `deploying` and commit.
   - **`deploying`.** Call `staging.run_staging(settings, session_factory, run_id, runner, transport)`. On error, leave the status at `deploying` so a restart retries the redeploy on the same execution. On success, set `live_at=now()` and the status to `live`. Return the staging drafts plus `ArtifactDraft("change_report", …)` with the metrics from step 7 and the regression evidence (smoke result, and the build passing in Docker, labelled as such).
6. **Workflow, worker and executor wiring.**
   - `research.py#make_executor`: add a `CHANGE_REQUEST` branch and update the docstring.
   - `worker.py`: `gated = stage.kind in GATED_STAGES or any(d.kind == "change_brief" for d in drafts)`. Add `StageKind.CHANGE_REQUEST` to `cleans_up`.
   - `workflow.py`: add `reopen_change_stage(session, stage, actor)`. It allows only `CHANGE_REQUEST` and only from `APPROVED`/`CANCELLED`/`FAILED`/`REJECTED`, sets `PENDING` and writes a `STAGE_TRANSITIONED` event. It does not change `TRANSITIONS`.
   - `record_decision`: add a `CHANGE_REQUEST` branch that requires the `change_brief` artifact of the latest run via `require_run_artifact`.
7. **Routes (`routes/workflow.py`) and schemas.**
   - **Submit.** `POST /{venture_id}/change-requests` with body `{text, requested_by}`, 1–4000 chars. Lock the stage with `lock_stage`, call `ensure_predecessors_approved`, and return 409 `change_request.already_active` when an active row exists. Insert the row with `number = max+1`, reopen the stage if needed, and call `start_run`. Return 201 `{change_request, run}`. 422 on a body that fails validation.
   - **List.** `GET /{venture_id}/change-requests` returns `ChangeRequestOut` with `metrics`, computed on read:
     - `cycle_time_seconds = live_at - created_at` (null until live)
     - `cost_usd` = the sum of `Run.cost_usd` for change-stage runs since `created_at` + `total_cost_usd(execution)`; `cost_complete=false` when any part is unknown
     - `approvals` = count of `Approval` rows on the change stage since `created_at`
     - `failures` = count of `RUN_FAILED`/`RUN_ATTEMPT_FAILED` `AuditEvent`s since `created_at`
     - `pr_urls`, `base_branch`, `stacked`, `status`
   - **Approve.** In `approve_stage`, after `decide` for `CHANGE_REQUEST`, set the active change to `approved`, call `reopen_change_stage` and `start_run` (idempotency key `change-{id}-implement`).
   - **Reject.** Leaves the change `drafting`. The stage is `REJECTED`, which is startable, so the existing start route re-drafts.
   - **Cancel.** For `CHANGE_REQUEST`: `implementing` schedules `check_for_merge`, `deploying` schedules `stop_staging`, then mark the change `cancelled`. `find_execution` delegates to `latest_execution`.
8. **Web.**
   - `lib/api.ts`: add types `ApiChangeRequest`/`ApiChangeMetrics` and `submitChangeRequest`/`listChangeRequests`.
   - `venture-workspace.tsx`: show the panel only when `staging` is approved. It has a textarea plus submit, the brief (latest `change_brief` artifact via `listArtifacts`) with approve/reject, and a list of changes showing status, PR link, "stacked on previous PR" and metrics ("unavailable" for nulls). Poll as the page already does (assumed — confirm at build).
9. **Tests.** See the Test Plan. Stub every subprocess with the runner fake already used in `test_sdlc.py`/`test_staging.py` (assumed shape — confirm at build) and every HTTP call with `httpx.MockTransport`.

## Test Plan

| Test | Expected |
|------|----------|
| AC1: submit while `staging` is not approved | 409 `stage.prerequisite_not_approved` with `blocking` naming the unapproved stages. No row is created. |
| AC1: submit on a staged venture | 201. The change row is `drafting` with number 1. The stage moves `pending→in_progress`. One queued run. |
| AC1: second submit while one is active | 409 `change_request.already_active`. |
| AC1: empty or oversized text | 422 with the standard error envelope. |
| AC2: brief run with mocked OpenRouter | The `change_brief` artifact holds the PRD/architecture/PR/issue context in its prompt (asserted on the captured request). The stage is `awaiting_approval`. `Run.cost_usd` is recorded. |
| AC2: brief run without an API key | The run fails with a permanent error and the change stays `drafting`. |
| AC2: approve without a brief artifact | 409 or 422 from `require_run_artifact`. |
| AC2/AC3: approve the brief | Run 2 is queued on the same stage and the change is `approved`. |
| AC3: run 2 SDLC step, previous PR open | A new `SdlcExecution` with `change_request_id` set, a feature ID different from the first, and `pr_urls == []`. The spec has `target_branch: <prev headRefName>`. `git fetch`/`reset` happen before `push HEAD:main`. The plugin prompt uses the new feature ID. The Linear prompt holds `vw-change:<id>` and not `vw-run:`. Logs are under `logs/<feature_id>/`. |
| AC3: previous PR merged | Base `main` and `stacked=false`. No `target_branch`. |
| AC3: previous PR closed unmerged | The run fails with `change_request.base_closed` and the change is `failed`. |
| AC3: staging step | `resolve` uses the change execution's single open PR head. The deployment is recorded for run 2. The change is `live` with `live_at` set. The stage is `approved`. The artifacts include `staging_url`, `smoke_test` and `change_report` with the PR URL. |
| AC3: failed redeploy, then restart | The change stays `deploying`. The restart creates a new deployment and no new `SdlcExecution`. |
| AC3: cancel during implementing / deploying | `check_for_merge` / `stop_staging` is scheduled. The change is `cancelled`. `stop` finds the change-run deployment. |
| AC3: second change after the first goes live | The stage reopens from `approved`. Number 2. The base is change 1's open PR head. |
| AC4: migration upgrade with an existing first-delivery execution | The row is kept with `change_request_id NULL`. A second first-delivery row for the same venture still violates the partial index. |
| AC4: migration downgrade | Change rows are removed and the old unique constraint is restored. |
| AC4: existing `test_sdlc.py` / `test_staging.py` / `test_workflow_api.py` suites | Pass unchanged apart from the updated expectations listed in Files to Change. The first-delivery feature ID, log path and marker are unchanged. |
| AC4: change spec content | It contains the "keep existing tests passing, add delta tests" requirement. `change_report.regression` records the smoke result and the Docker build status. |
| AC5: list endpoint after a full cycle | `cycle_time_seconds = live_at - created_at`. `cost_usd` = brief run + run 2 + SDLC sessions. `approvals == 1`. `failures` counts the stubbed failed attempts. |
| AC5: unknown session cost | `cost_usd` is null or partial with `cost_complete=false`. The UI shows "unavailable". |
| Run monitor with a change execution | Shows the change PRs and the log tail from `logs/<feature_id>/`. |
| Web: workspace panel | Hidden until staging is approved. Submit calls the API. The brief approve button calls `approveStage('change_request')`. The list renders metrics and the stacked note. |

## Risks / Open Questions

| Risk | Mitigation |
|------|------------|
| **AC1 eligibility decision.** Reuse the `StageKind` order in `ensure_predecessors_approved` rather than writing a new check. Rejected: a dedicated eligibility query that duplicates it. | Covered by the 409 test. |
| **AC2 decision.** The brief run is the only approval gate. It is gated per run by the presence of a `change_brief` draft, not by stage kind, so run 2 lands on `approved`. Rejected: putting `CHANGE_REQUEST` in `GATED_STAGES`, which would demand a second, post-deploy approval the spec does not ask for. | Worker test for both runs. **Open question:** does product want a final "accept the change" approval? (Assumed no under `--auto`.) |
| **AC3 decision.** Run 2 composes `run_sdlc` then `run_staging` on one run. The status column (`implementing`/`deploying`) makes each step idempotent across `ExecutorPending` polls, and `run_sdlc` is never re-entered after it completes. That matters because its `verify` makes `gh` calls on every poll. | Covered by the "SDLC called once" assertion in the test. |
| **AC3 decision.** The base is the previous open PR head, else `main`. Refuse when the previous PR is closed unmerged. The app never merges. | **Risk:** a manual merge of the previous PR during run 2 moves `main` and fails it via the `base_shas` check in `_Flow` (merge detection). **Validation:** test it with a stubbed sha change. **Open question:** should that case auto-rebase onto `main` instead? (Assumed fail-and-resubmit.) |
| `target_branch` support in plugin 5.4.0 is unverified in this repo (assumed — confirm at build). | **Validation:** at build, run a plugin preflight with a stub spec. If it is unsupported, fall back to the spec body instruction and record that in `change_report`. |
| The feature ID format `VW-<n><NNN>` is assumed to pass the plugin's ID regex (assumed — confirm at build). It is unique per (venture, number≤999). | Cap `number` at 999 and return 409 `change_request.limit_reached` past that. |
| **Consumer ordering.** `base_shas` must be recorded *after* the change spec push and the clone refresh, or the merge guard fires on the app's own push. | Keep the existing order in `_Flow.provision`. The test asserts the command order. |
| **Consumer ordering.** Three readers assume one execution: `routes/workflow.py#find_execution`, `staging.py#_Flow.resolve` and `sdlc.py#check_for_merge`. A missed one returns an arbitrary row. | All three switch to `latest_execution`. Grep for `SdlcExecution.venture_id ==` at build. Covered by a regression test with two executions. |
| The old unique constraint's name in `0004` is unknown (assumed `sdlc_executions_venture_id_key`). | Read `0004_sdlc_executions.py` at build. The migration test covers it. |
| A failed redeploy takes the old staging version down (containers are replaced before smoke). | Accepted for MVP. A retry reuses the execution. Blue/green is out of scope. |
| **Degenerate inputs.** No previous completed execution (first delivery failed but the stage was approved manually); several open product PRs; zero product PRs. | No completed execution → `change_request.no_delivery`. More than one open PR → `change_request.base_ambiguous`. Zero PRs → `change_request.base_closed`. Each gets a unit test. |
| **Degenerate inputs.** Brief model output missing `acceptance_criteria` or empty. | Validation rejects it as `change_request.invalid_brief` (permanent). The user can restart. |
| **Degenerate inputs.** Metrics with no runs, no `live_at` or partial costs. | Each metric is nullable. `cost_complete` is false when any part is unknown. Never report 0 for unknown. |
| Concurrent submits racing past the active check. | The partial unique index `uq_change_requests_venture_id_active` catches it. Map the `IntegrityError` to 409. |
| "Regression tests confirm previously working behavior" means the venture's own test suite running in the Docker build plus the smoke test. A passing build does not prove behaviour is preserved. | `change_report` labels the evidence precisely. **Open question:** is a recorded first-delivery smoke baseline comparison required? (Assumed no.) |
| Scope: no shared package is touched. All changes stay in `agent-workspace`. | None needed. |

## Rollback / Config notes

- **migration_data** `0007_change_requests` — creates `change_requests`, adds `sdlc_executions.change_request_id`, and swaps the unique constraint for the partial index `uq_sdlc_executions_venture_id_initial`; envs: dev,staging,prod; rollback: `alembic downgrade 0006_run_cost` (deletes change-request executions and rows first, then restores `UNIQUE(venture_id)`).
- No new settings or flags. Brief drafting reuses `OPENROUTER_API_KEY` (and the model setting used by PRD or architecture — (assumed — confirm at build) which one). SDLC and staging reuse `sdlc_execution_enabled`, `SDLC_*` and `staging_docker_path`. When they are off, run 2 fails with the existing `sdlc.disabled` and staging refusal errors.
- Code rollback: revert the PR, then downgrade. Existing ventures are unaffected in either direction because first-delivery rows keep `change_request_id NULL`.
- Workspace files: change logs go to `<workspace>/logs/<feature_id>/`. Existing logs stay in place.

## Out of Scope

- Merging pull requests, auto-rebasing stacked PRs, and retargeting a PR after a manual merge.
- Blue/green or zero-downtime staging redeploys.
- Several concurrent changes per venture, and editing a change after submission (cancel and resubmit instead).
- Re-running research, PRD or architecture as part of a change.
- A separate post-deploy acceptance approval.
- Comparing regression results against a stored baseline beyond the build and smoke tests.
- Production deployment.
## Verified after planning

- Plugin 5.4.0 supports target_branch (scripts/plan/preflight.py persist_target_branch; the branch must exist on origin). Issue-key pattern is [A-Z]+-\d+, so VW-<venture><NNN> is valid; each venture has its own repos, so IDs only need to be unique inside them.

## Decisions after test planning (binding)

- Change metrics are bounded on both ends: from the change's created_at to its terminal time, scoped by the change's own runs and execution. A later change never alters an earlier one's numbers.
- Brief approval, stage reopen and start of run 2 happen in one database transaction; if any part fails nothing changes.
- A change whose run ends for good (exhausted retries, lease expiry, permanent error) is marked failed, which is not "active", so the user can retry it or submit a new one.
- A late worker result never overwrites a cancelled or failed change (re-read status under the row lock before writing).
- A change cancelled or failed after its code was built does not become the base of the next change. Only a change that reached live on staging (or the first delivery) is a base.

- Staging resolve and merge check read the execution that belongs to the run being processed (its change, or the first delivery), never simply the newest row; only the monitor shows the newest execution. A retry of a failed change reuses that change and its execution.
