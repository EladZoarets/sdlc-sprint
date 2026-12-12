<!-- review-start -->

# Final integration review — ELA-17

Status: passed

## Findings

### FIR-01 — Finalize-transaction failures bypass the attempt cap and loop through lease reclaim forever
ID: FIR-01
Severity: non-blocking
Tasks involved: T-01, T-02, T-03
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/worker.py`, `agent-workspace/apps/api/src/agent_workspace_api/models.py`, `agent-workspace/apps/api/src/agent_workspace_api/workflow.py`

Scenario:
A non-stub executor is plugged into `app.state.executor` (the documented extension point; the plan says real executors will replace the stub). It returns two `ArtifactDraft`s with the same `kind`, or a `kind` longer than 50 characters or a `title` longer than 200 characters. The executor call returns normally, so the worker counts it as a success. In the finalize transaction, the flush of the artifacts violates T-01's `uq_artifacts_run_id_kind` constraint or the `String(50)`/`String(200)` column limits. The `IntegrityError`/`DataError` escapes `process_next_job`. `run_worker`'s catch-all logs "Worker poll failed" and the transaction rolls back. The run stays `running` with its lease set. After `RUN_LEASE_SECONDS` the claim query reclaims it, `attempt += 1` with no cap check, the executor runs again and the same finalize failure happens. This repeats forever. The same unbounded reclaim also applies when the executor reliably crashes the process (for example OOM): each restart reclaims the run with a higher attempt and never fails it.

Expected behavior:
`RUN_MAX_ATTEMPTS` ("executor attempts before a run fails", plan §Rollback/Config notes) bounds every path that re-executes a run. After the cap is reached, the run and stage become `failed` with a structured `error_code` and `run.failed` audit event (AC2 retry semantics, AC4 structured errors/audit). The stage then becomes startable again through T-02's `start_run`.

Actual behavior:
The cap is only checked on the executor-exception branch. A failure in the finalize transaction is not recorded as an attempt failure, and the claim path increments `attempt` without comparing it to `run_max_attempts`. The run never reaches `failed`. No `run.attempt_failed`/`run.failed` audit event is written. The stage stays `in_progress`, so T-02's `start_run` rejects a retry with `run.already_active`: the stage is not in `STARTABLE` and an active run exists. The only exit is a manual cancel. The executor also re-runs side effects every lease period.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/worker.py:88` — on claim, `run.attempt += 1` is applied to a lease-expired run with no `run_max_attempts` check.
`agent-workspace/apps/api/src/agent_workspace_api/worker.py:115` — `session.add_all(Artifact(...))` writes executor-supplied `kind`/`title` with no validation against the T-01 constraints.
`agent-workspace/apps/api/src/agent_workspace_api/worker.py:133` — `run.attempt < settings.run_max_attempts` is evaluated only inside the `error_code is not None` branch.
`agent-workspace/apps/api/src/agent_workspace_api/worker.py:156` — `run_worker` swallows the finalize exception with a log line only, and the run row is left `running`.
`agent-workspace/apps/api/src/agent_workspace_api/models.py:145` — `UniqueConstraint("run_id", "kind")` on `artifacts` (T-01), which a duplicate-kind draft list violates at finalize.
`agent-workspace/apps/api/src/agent_workspace_api/workflow.py:189` — `start_run` raises `run.already_active` while the stuck run stays active, which blocks retry.

Required fix:
In the claim transaction, when a reclaimed run already has `attempt >= run_max_attempts`, mark the run `failed` (`error_code="run.lease_exhausted"` or similar) and transition the stage to `failed` with a `run.failed` event instead of executing it again. Separately, validate the executor's drafts before finalizing: reject duplicate kinds and over-length fields, and treat them like an executor exception (`error_code="executor.invalid_output"`). Then a bad output goes through the existing retry/fail branch instead of an exception that escapes the transaction. Add a worker test for both paths.

<!-- review-end -->

Final integration review: status=passed; 0 blocking; 1 non-blocking.

## Out-of-bundle reads
- `agent-workspace/apps/api/tests/test_health.py` — confirmed that `running_server` accepts `env` and exports `Server`, which the modified restart tests depend on (the file is listed for T-03 but absent from the diff).
- `agent-workspace/apps/api/src/agent_workspace_api/db.py` — confirmed that the per-request session rolls back on `ApiError`, so the `start_run` IntegrityError-to-409 path leaves no partial state.
