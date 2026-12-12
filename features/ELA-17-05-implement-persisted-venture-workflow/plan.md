## At a Glance

**What's changing:** The API gains a real workflow engine for venture stages. Stages can now only move forward along allowed paths, and a stage cannot start until the stage before it has been approved. Stage work runs as durable jobs stored in Postgres, so a restarted server picks up unfinished work and a retried request never creates duplicate work. New endpoints let a client start or retry a stage, approve, reject or cancel it, and read its runs, artifacts and a full audit trail, including any recorded errors.

**Solutions:** 1 solution → 1 PR

- **solution** `default` — the whole workflow engine, its endpoints, storage changes and tests; repos: agent-workspace; prs: 1

**Watch out for:**
- Breaking behaviour: the existing stage `PATCH` endpoint no longer accepts any status in any order. Invalid moves now return 409, so existing tests and any client that relied on free-form changes must be updated.
- New database migration `0002` adds a table and columns, plus a partial unique index that allows only one active run per stage.
- A background worker now starts with the API process. It is on by default and switched off by a setting. Tests switch it off and drive the worker by hand.
- The real stage executor is a deterministic stub. Real research, PRD or architecture agents are not part of this change.
- Approving a stage does not start the next one automatically. The client must call the start endpoint.

## Summary / Decision

Add a code-defined stage state machine (`workflow.py`) that every stage write goes through: the new start, approve, reject and cancel commands and the existing `PATCH`. Each write locks the stage row (`SELECT … FOR UPDATE`) and records an audit event in the same request transaction (`db.py#get_session`). Durable execution reuses the existing `runs` table as the job table. Migration `0002` adds `attempt`, `idempotency_key`, `lease_expires_at`, `error_code` and `error_message`, plus a partial unique index that allows one active run per stage. A new `audit_events` table is ordered by an identity `sequence` column. An in-process worker claims jobs with `FOR UPDATE SKIP LOCKED` plus a lease. It runs a pluggable executor callable (a deterministic stub by default) outside any transaction. It then finalizes in a new transaction that checks the claimed attempt is still current, so a stale or cancelled job's result is discarded. Retry safety comes from three layers: an optional `Idempotency-Key` on start/retry, unique on `(stage_id, idempotency_key)`; the one-active-run index; and artifacts written atomically with run completion, unique on `(run_id, kind)`. Gates are defined in code (`research`, `prd`, `architecture` need human approval; other stages approve themselves when their run succeeds). That follows the discovery assumption and avoids a config surface nobody varies yet.

## Component / Sequence Diagram

```mermaid
sequenceDiagram
    actor Client
    participant API as WorkflowRoutes
    participant WF as workflow
    participant PG as Postgres
    participant W as worker

    Client->>API: POST /ventures/{id}/stages/research/runs (Idempotency-Key)
    API->>WF: start_run(stage)
    WF->>PG: lock stage FOR UPDATE, check predecessors approved
    WF->>PG: INSERT run(queued), stage=in_progress, audit events
    API-->>Client: 202 RunOut
    W->>PG: claim queued or lease-expired run FOR UPDATE SKIP LOCKED, attempt+=1, lease
    W->>W: executor(stage, run) outside transaction
    W->>PG: lock run, verify status=running and attempt unchanged
    alt executor ok
        W->>PG: INSERT artifacts, run=succeeded, stage=awaiting_approval or approved, audit
    else executor raised
        W->>PG: run=queued (attempt < max) or failed + stage=failed, error_code, audit
    end
    Client->>API: POST /ventures/{id}/stages/research/approve
    API->>WF: record_decision(approved)
    WF->>PG: require awaiting_approval, INSERT approval, stage=approved, audit
    API-->>Client: 200 StageOut
```

## Files to Change

| File | Action | Why |
|------|--------|-----|
| `agent-workspace/apps/api/src/agent_workspace_api/models.py` | modify | Add run job columns, `Artifact.run_id`, `AuditEvent` model and `AuditEventType` enum for persisted workflow state (AC1, AC2, AC4). |
| `agent-workspace/apps/api/migrations/versions/0002_workflow_engine.py` | create | Schema delta after `0001_initial_venture_schema` for jobs, idempotency, artifacts link and audit events (AC1, AC2, AC4). |
| `agent-workspace/apps/api/src/agent_workspace_api/workflow.py` | create | Single owner of the transition table, gate config, predecessor check, row locking and audit recording, so every write path obeys the same rules (AC1, AC3). |
| `agent-workspace/apps/api/src/agent_workspace_api/worker.py` | create | Durable job claim, lease, execute and finalize loop with the stub executor; needed for restart resume and retry (AC2). |
| `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py` | create | Start/retry, approve, reject, cancel, runs, artifacts and events endpoints (AC3, AC4); kept apart so `ventures.py` stays CRUD-sized. |
| `agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py` | modify | Route `update_stage_status` through `workflow.transition_stage` and expose `find_stage` reuse with a lock (AC3). |
| `agent-workspace/apps/api/src/agent_workspace_api/schemas.py` | modify | Add `StageDecision`, `RunOut`, `ArtifactOut`, `AuditEventOut`, `AuditEventList` following `RequestModel`/`ResponseModel`. |
| `agent-workspace/apps/api/src/agent_workspace_api/errors.py` | modify | Let `ApiError` carry optional `details` so transition errors report `from`/`to` in the existing envelope (AC4). |
| `agent-workspace/apps/api/src/agent_workspace_api/settings.py` | modify | Add worker settings: enabled flag, poll interval, lease seconds, max attempts. |
| `agent-workspace/apps/api/src/agent_workspace_api/main.py` | modify | Register the workflow router and start or stop the worker task in `lifespan`. |
| `agent-workspace/apps/api/src/agent_workspace_api/db.py` | verify | Confirms one transaction per request (`get_session`); the worker opens its own `session_factory.begin()` transactions. |
| `agent-workspace/apps/api/tests/conftest.py` | modify | Build the `app` fixture with `worker_enabled=False` so API tests stay deterministic. |
| `agent-workspace/apps/api/tests/test_workflow_api.py` | create | Tests for transitions, gates, approve/reject/cancel, idempotent start and the events/runs/artifacts queries (AC1, AC3, AC4). |
| `agent-workspace/apps/api/tests/test_worker.py` | create | Tests for claim, lease reclaim, retry-until-max, stale-finalize discard and no duplicate artifacts (AC2, AC4). |
| `agent-workspace/apps/api/tests/test_ventures_api.py` | modify | Rewrite `test_patch_stage_*` tests that rely on free-form status changes. |
| `agent-workspace/apps/api/tests/test_restart.py` | modify | Fix the `prd` in-progress setup (now blocked by gating); add a test that a queued run finishes after a process restart (AC2). |
| `agent-workspace/apps/api/tests/test_migrations.py` | modify | Update `TABLES`, expected constraint and index names, and round trip for 0002. |
| `agent-workspace/apps/api/tests/test_persistence.py` | modify | Extend required-column, enum-acceptance and cascade tests to the new columns and table. |
| `agent-workspace/apps/api/tests/test_health.py` | verify | Reuse `running_server(database_url, env=...)` for the restart-resume test. |
| `agent-workspace/README.md` | modify | Add the new routes and the worker environment variables to the API tables. |

## Verified Implementation Evidence

- agent-workspace/apps/api/src/agent_workspace_api/models.py:1-156
  - `Run` has only `status/started_at/finished_at`; `Artifact` has no run link; `checked_enum` uses varchar + CHECK; `NAMING_CONVENTION` drives constraint names.
  - Sets the exact column delta for 0002 and the naming that the migration tests assert.
- agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py:43-135
  - `find_stage` iterates `venture.stages` without a lock; `update_stage_status` only refuses `GATE_DECISIONS` with 422 `stage.gate_decision_not_allowed`.
  - Tech Lead can size the PATCH rewrite and the reuse of `find_venture`/`find_stage` without re-reading.
- agent-workspace/apps/api/src/agent_workspace_api/errors.py:20-89
  - `ApiError(status_code, code, message)` has no details; `error_response` already supports `details`; unhandled errors never echo exception text.
  - The `errors.py` change is one optional parameter; executor errors must likewise persist only type-name and fixed messages.
- agent-workspace/apps/api/src/agent_workspace_api/db.py:1-21 and main.py:1-28
  - `get_session` = `session_factory.begin()` per request; `create_app` already owns `lifespan`, `engine`, `session_factory`.
  - The worker hooks into the existing lifespan and reuses `app.state.session_factory`.
- agent-workspace/apps/api/migrations/versions/0001_initial_venture_schema.py:1-130
  - Helpers `entity_columns`, `parent_constraint`, `one_of`; `op.f()` names; downgrade drops tables in reverse.
  - 0002 should import-copy these helper shapes (Alembic revisions cannot import each other cleanly; duplicate small helpers).
- agent-workspace/apps/api/tests/conftest.py:1-93, test_restart.py:1-65, test_health.py:62-74
  - `clean_database` truncates `Base.metadata.sorted_tables` (new tables included automatically); `app` fixture builds `Settings(database_url=...)`; `running_server` accepts `env`; restart test PATCHes `prd` to `in_progress` while `research` is pending.
  - Pins exactly which fixtures and tests change.
- agent-workspace/apps/api/tests/test_migrations.py:13-152
  - `TABLES` hardcodes five tables; `test_models_match_migrations` uses `compare_type` + `compare_server_default`.
  - Server defaults in models and 0002 must match exactly or this test fails.

## Implementation Steps

1. **Models** (`models.py`): add `AuditEventType(StrEnum)` with `stage.transitioned`, `run.queued`, `run.started`, `run.succeeded`, `run.attempt_failed`, `run.failed`, `run.cancelled`, `approval.recorded`. Extend `Run` with `attempt: int` (`server_default="0"`), `idempotency_key: str | None` (`String(200)`), `lease_expires_at: datetime | None`, `error_code: str | None` (`String(100)`), `error_message: str | None` (`String(500)`), plus `UniqueConstraint("stage_id", "idempotency_key")` and a partial unique `Index("uq_runs_stage_id_active", "stage_id", unique=True, postgresql_where=status IN ('queued','running'))`. Extend `Artifact` with `run_id` (FK `runs.id` CASCADE, nullable) and `UniqueConstraint("run_id", "kind")`. Add `AuditEvent(Entity)`, table `audit_events`: `sequence` (`BigInteger`, `Identity()`, unique), `venture_id` (FK CASCADE, not null), `stage_id` (FK CASCADE, null), `run_id` (FK CASCADE, null), `event_type` (`checked_enum(AuditEventType, "event_type", 64)`), `actor` (`String(200)`), `from_status`/`to_status` (`String(32)`, null), `error_code` (`String(100)`, null), `details` (`JSONB`, Python `default=dict`, no server default), plus `Index("ix_audit_events_venture_id_sequence", "venture_id", "sequence")`.
2. **Migration** `0002_workflow_engine.py`, with `down_revision = "0001_initial_venture_schema"`: `add_column` for runs and artifacts (the `attempt` column uses `server_default=sa.text("0")`, not null), add the constraints and index with `op.f()` names matching `NAMING_CONVENTION`, then `create_table("audit_events")` using local copies of `entity_columns`, `parent_constraint` and `one_of`. `downgrade()` drops in reverse order. Run `test_models_match_migrations` early to catch default or type drift.
3. **Workflow core** (`workflow.py`):
   - `GATED_STAGES = frozenset({RESEARCH, PRD, ARCHITECTURE})`.
   - `TRANSITIONS: dict[StageStatus, frozenset[StageStatus]]`:
     - `pending→{in_progress, cancelled}`
     - `in_progress→{awaiting_approval, approved, failed, cancelled}`
     - `awaiting_approval→{approved, rejected, cancelled}`
     - `failed→{in_progress, cancelled}`
     - `rejected→{in_progress, cancelled}`
     - `approved→∅`, `cancelled→∅`
   - `lock_stage(session, venture_id, kind)`: `select(Stage).where(...).with_for_update()`, raising the existing 404 codes.
   - `transition_stage(session, stage, target, actor, run=None)` enforces the following, then writes a `stage.transitioned` event:
     - same status is a no-op that returns the stage with no event (keeps `test_patch_stage_same_status_is_idempotent`);
     - a target not in `TRANSITIONS` gives 409 `stage.invalid_transition` with details `{from, to}`;
     - `approved` reached through the gate path for a gated stage needs the `approval` flag.
   - `ensure_predecessors_approved(session, stage)`: every stage earlier in `StageKind` order must be `approved`, else 409 `stage.prerequisite_not_approved` with details `{blocking: [kinds]}`. Lock order is always pipeline order, to avoid deadlocks.
   - `start_run(session, stage, idempotency_key, actor)`:
     - if the key matches an existing run, return `(run, replayed=True)`;
     - otherwise require `pending`/`failed`/`rejected` and approved predecessors;
     - insert a `Run(queued, attempt=0)`, move the stage to `in_progress` and record `run.queued`;
     - flush, and map an `IntegrityError` on `uq_runs_stage_id_active` to 409 `run.already_active`.
   - `record_decision(session, stage, decision, decided_by, comment)`: require `awaiting_approval`, else 409 `stage.not_awaiting_approval`. Insert an `Approval`, transition, and record `approval.recorded`.
   - `cancel_stage(session, stage, actor)`: an already-cancelled stage is a no-op 200; `approved` gives 409. Set the active run to `cancelled` (`run.cancelled`), then move the stage to `cancelled`.
   - `record_event(...)`: the single helper that adds an `AuditEvent`.
4. **PATCH** (`routes/ventures.py#update_stage_status`): keep the 422 gate refusal first, then `lock_stage`, then `ensure_predecessors_approved` when the target is `in_progress`, then `transition_stage(actor="api")`. PATCH never creates a run; it stays a manual operator override.
5. **ApiError details** (`errors.py`): add `details: dict[str, Any] | None = None` to `ApiError.__init__` and pass it through in `handle_api_error`. Only enum values and kind names go in it, never user input.
6. **Worker** (`worker.py`):
   - Define `ArtifactDraft` (a dataclass of kind, title, uri, content), `Executor = Callable[[StageKind, uuid.UUID], list[ArtifactDraft]]` and `stub_executor` (deterministic: one `summary` artifact titled after the stage).
   - `process_next_job(session_factory, executor, settings, now=None) -> uuid.UUID | None`:
     - **Claim transaction.** Select a run with `status='queued' OR (status='running' AND lease_expires_at < now)`, ordered by `created_at, id`, using `FOR UPDATE SKIP LOCKED` with limit 1. Set it to running, `attempt += 1`, `started_at` (first claim only) and `lease_expires_at = now + lease`. Record `run.started` and capture `claimed_attempt`.
     - **Execute.** Call the executor with no open transaction.
     - **Finalize transaction.** Lock the run. If `status != running` or `attempt != claimed_attempt`, discard the result.
       - On success: insert the artifacts with `run_id`, set the run to `succeeded` and `finished_at`, then move the stage to `awaiting_approval` (gated) or `approved` (`actor="system"`). Record `run.succeeded`.
       - On an exception: set `error_code=f"executor.{type(error).__name__}"[:100]` and the fixed `error_message="The stage executor failed."`. If `attempt < max_attempts`, requeue (`run.attempt_failed`). Otherwise set the run and the stage to `failed` (`run.failed` with `error_code`).
       - Log only the type name, following `errors.py`.
   - `async run_worker(app_state, settings)`: loop over `await asyncio.to_thread(process_next_job, ...)`, then sleep `worker_poll_seconds` when idle. Catch and log the type name of `OperationalError`, then continue.
7. **Settings**: `worker_enabled: bool = True`, `worker_poll_seconds: float = 1.0`, `run_lease_seconds: int = 300`, `run_max_attempts: int = 3`.
8. **Main** (`main.py#create_app`): resolve settings once and include `workflow.router`. In `lifespan`, if `worker_enabled`, start `asyncio.create_task(run_worker(...))`, then cancel and await it before `engine.dispose()`. Store the executor on `app.state.executor` (default `stub_executor`) so tests can swap it.
9. **Routes** (`routes/workflow.py`, prefix `/ventures`):
   - `POST /{venture_id}/stages/{kind}/runs`: optional `Idempotency-Key` header (max 200, else 422). Returns 202 `RunOut`, or 200 on a replay.
   - `GET /{venture_id}/stages/{kind}/runs`: runs, newest attempt first, including `error_code`/`error_message`.
   - `POST /{venture_id}/stages/{kind}/approve` and `/reject`: body `StageDecision{decided_by: Name, comment: Description | None}`. Returns 200 `StageOut`.
   - `POST /{venture_id}/stages/{kind}/cancel`: returns 200 `StageOut`.
   - `GET /{venture_id}/stages/{kind}/artifacts`: returns `list[ArtifactOut]`.
   - `GET /{venture_id}/events?limit=1..200&cursor=&stage=&event_type=`: returns `AuditEventList{items, next_cursor}`. Keyset is on `sequence`; the cursor is base64 of the sequence, mirroring `encode_cursor`/`decode_cursor` and `pagination.invalid_cursor`.
10. **Schemas**: add the response and request models above. `AuditEventOut` exposes `sequence, event_type, stage_kind?, run_id, actor, from_status, to_status, error_code, details, created_at`.
11. **Tests and fixtures**: in `conftest.py`, pass `worker_enabled=False`. Rewrite the PATCH tests, fix `test_restart.py`, update the migration and persistence tests, and add the new test files (see Test Plan).
12. **README**: add the route rows and the `WORKER_ENABLED`, `WORKER_POLL_SECONDS`, `RUN_LEASE_SECONDS` and `RUN_MAX_ATTEMPTS` rows. Run ruff, `mypy --strict` and pytest.

## Test Plan

| Test | Expected |
|------|----------|
| Start `research` on a new venture | 202, run `queued`, stage `in_progress`, events `run.queued` + `stage.transitioned` persisted (AC1) |
| Start `prd` while `research` is not `approved` | 409 `stage.prerequisite_not_approved`, `details.blocking == ["research"]`, nothing persisted (AC3) |
| Start with same `Idempotency-Key` twice | Second call 200 with the same run id; exactly one run row (AC2) |
| Start twice without key while run active | Second call 409 `run.already_active`; one run (AC2) |
| Worker processes queued gated run | Run `succeeded`, attempt 1, one artifact with `run_id`, stage `awaiting_approval` (AC1) |
| Worker processes non-gated stage (`sdlc_run`) after predecessors approved | Stage `approved` with `actor="system"` event, no `Approval` row (AC1) |
| Approve stage in `awaiting_approval` | 200, stage `approved`, `Approval` row, `approval.recorded` event (AC3) |
| Approve/reject stage not awaiting approval | 409 `stage.not_awaiting_approval` (AC3) |
| Reject then restart the same stage | Reject → `rejected`; start → new run attempt record, stage `in_progress` (AC3) |
| Cancel stage with queued run | Stage `cancelled`, run `cancelled`; worker never executes it; second cancel is a 200 no-op (AC3) |
| Cancel approved stage | 409 `stage.invalid_transition` (AC3) |
| PATCH `prd` → `in_progress` while research pending | 409 `stage.prerequisite_not_approved` (AC3) |
| PATCH invalid edge (`pending` → `awaiting_approval`) | 409 `stage.invalid_transition`, details `{from, to}` (AC1) |
| PATCH `approved`/`rejected` | Still 422 `stage.gate_decision_not_allowed` |
| Executor raises, attempts < max | Run back to `queued`, `error_code="executor.<Type>"`, `run.attempt_failed` event; message has no exception text (AC4) |
| Executor raises on final attempt | Run and stage `failed`, `run.failed` event with `error_code`, visible in `GET .../runs` and `GET .../events` (AC4) |
| Run `running` with expired lease (simulated crash) | Next `process_next_job` reclaims it, attempt increments, completes once; exactly one artifact set (AC2) |
| Stale finalize (attempt changed or run cancelled mid-execution) | Result discarded; no artifacts, status unchanged (AC2) |
| Concurrent claim from two sessions | `SKIP LOCKED` → only one claims the run (AC2) |
| `GET /ventures/{id}/events` pagination and filters | Ordered by `sequence`; `next_cursor` round trip; `stage`/`event_type` filter; bad cursor → 422 `pagination.invalid_cursor` (AC4) |
| Restart resume (`test_restart.py`) | Server 1 (worker off) queues a research run; server 2 started with `WORKER_ENABLED=true` drives it to `awaiting_approval` (AC2) |
| `test_models_match_migrations`, upgrade/downgrade round trip | No diff; `TABLES` includes `audit_events`; downgrade to 0001 then upgrade preserves data |
| Persistence: partial unique index | Second `queued` run for same stage rejected by DB; `succeeded` + `queued` allowed |

## Risks / Open Questions

| Risk | Mitigation |
|------|------------|
| AC1 "configured gates" decision: gates and transitions are code constants, not settings or DB rows (discovery assumption, not a developer decision). | One constant `GATED_STAGES` in `workflow.py`; tests import it. Open question: should gates become per-venture data later? |
| AC2 "no duplicate side effects" decision: three-layer guard (Idempotency-Key unique, one-active-run partial index, artifacts unique `(run_id, kind)` written in the finalize transaction). Rejected a separate `jobs` table: `runs` already models one execution per stage. | Covered by idempotent-start, concurrent-claim and lease-reclaim tests. |
| Lease expires while a slow executor is still running → the job runs twice. The DB side is protected by the attempt check, but a real external side effect would repeat. | The stub has no external effects. Real executors must be idempotent per `(run_id, attempt)`. Default lease 300s is configurable. Validation: the stale-finalize test. |
| Consumer ordering: the stage status is read by the worker at finalize. If the stage was cancelled mid-run, finalize must not move it to `awaiting_approval`. | Finalize locks the run first and checks `status == running`. Cancel sets the run to `cancelled` inside the same lock, so finalize discards. Lock order is run then stage in the worker, and stage then run in the API (assumed — confirm at build; if a deadlock appears in tests, align both to stage → run). |
| AC3 decision: cancel is **stage-scoped** and `cancelled` is terminal. A cancelled predecessor permanently blocks later stages. | Open question for product: allow `cancelled → in_progress` restart, or a venture-level cancel? Out of scope for now. |
| AC3 decision: `rejected` allows rework (`rejected → in_progress` via start), not a terminal venture failure. | Open question: should rejection require a new artifact before re-approval? Not enforced. |
| PATCH can still move a stage to `in_progress`/`awaiting_approval` without a run (manual override), so a stage can sit `in_progress` with no job. | Kept to honour the discovery decision that PATCH obeys the same table rather than being removed. Open question: restrict PATCH to `cancelled` only? |
| Approval does not auto-start the next stage. | Explicit start keeps commands single-purpose. Open question: does product want auto-advance? |
| AC4: rejected API commands (409s) return the envelope but are **not** persisted as audit events, because the request transaction rolls back on `ApiError` (`db.py#get_session`). | Persisted errors = executor failures on `runs` + `run.failed`/`run.attempt_failed` events. Open question: persist refused commands through a separate session? |
| Audit `created_at` defaults to `now()`, the transaction start time, so many events share a timestamp. | Ordering and cursor use the identity `sequence` column, not `created_at`/uuid. |
| JSONB `details` / Identity column may produce Alembic autogenerate diffs under `compare_server_default`. | No server default on `details`; run `test_models_match_migrations` first (assumed — confirm at build). |
| Background worker inside the API process: multiple uvicorn workers or replicas each poll. | Safe due to `SKIP LOCKED`; default poll 1s. No queue library added (none present). |
| `find_stage` loads via relationship without a lock; reusing it for writes would race. | Writes use the new `workflow.lock_stage`; reads keep `find_stage`. |
| Web client (`apps/web`) StageStatus unions and local `decide()` unchanged. | No enum values change, so no web break; wiring the approvals screen is out of scope per discovery. |
| No authentication: `decided_by` and `actor` are client-supplied strings. | Validated as `Name` (1-200). Documented as untrusted in the README. |
| Claim query scans `runs` by status without a dedicated index. | Acceptable at current scale; add `ix_runs_status` only when a slow query is measured. |

## Rollback / Config notes

- **migration_data** `0002_workflow_engine` — adds `runs.attempt` (int not null default 0), `runs.idempotency_key`, `runs.lease_expires_at`, `runs.error_code`, `runs.error_message`, `uq_runs_stage_id_idempotency_key`, partial `uq_runs_stage_id_active`, `artifacts.run_id` + FK + `uq_artifacts_run_id_kind`, and table `audit_events`; envs: dev,staging,prod; rollback: `alembic downgrade 0001_initial_venture_schema` (drops new table and columns; audit history and run error data are lost).
- **setting** `WORKER_ENABLED` — starts the in-process job worker; default true; envs: dev,staging,prod; rollback: set false to stop job execution without a redeploy.
- **setting** `WORKER_POLL_SECONDS` — idle poll interval; default 1.0; envs: dev,staging,prod; rollback: revert to 1.0.
- **setting** `RUN_LEASE_SECONDS` — lease before a running job is reclaimed; default 300; envs: dev,staging,prod; rollback: revert to 300.
- **setting** `RUN_MAX_ATTEMPTS` — executor attempts before a run fails; default 3; envs: dev,staging,prod; rollback: revert to 3.
- Behaviour rollback: reverting the PR restores free-form `PATCH`. Run the downgrade **before** deploying the old code, or the old models will ignore the new columns, which is harmless because they are nullable or defaulted.

## Out of Scope

- Real stage executors (research, PRD or architecture agents) and any external integration; only the deterministic stub ships.
- Wiring the web approvals screen or changing `apps/web` types and API client.
- Authentication and authorization for approvals and actors.
- Venture-level cancel, auto-advance to the next stage, and gates configurable per venture or in the database.
- Persisting refused API commands as audit events.
- An external queue or workflow library, or a separate worker deployment.