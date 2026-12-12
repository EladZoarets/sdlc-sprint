<!-- review-start -->

# Final integration review — ELA-22

Status: passed

## Findings

### FIR-01 — Panel "Stop deployment" during a run uses the terminal stage cancel, so the venture can never deploy again, although a non-terminal stop exists
ID: FIR-01
Severity: non-blocking
Tasks involved: T-01, T-02
Files involved: `agent-workspace/apps/web/src/components/run-monitor-panel.tsx`, `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py`, `agent-workspace/apps/api/src/agent_workspace_api/staging.py`

Scenario:
1. The developer clicks Deploy. The staging stage is `in_progress` and the image build hangs or takes too long.
2. The run monitor panel (T-02) shows only one Stop control while the stage is `in_progress`: `cancelStage(ventureId, 'staging')`.
3. `POST /stages/staging/cancel` (T-01) cancels the stage and runs `stop_staging` in the background. That cleans up correctly, but the stage is now `cancelled`.
4. The panel then shows "Staging was cancelled and cannot be started again." No Deploy or Retry button appears, and this venture can never be staged again.

Expected behavior:
AC4 says failed deployments can be retried safely. Stopping a stuck or unwanted in-progress deployment should leave the stage retryable. T-01 already supports this path: `POST /staging/stop` works "whatever the status of its stage". It marks the row `STOPPED` and kills the build. The worker's next step then sees `STOPPED` in `_Flow.step` and raises `PermanentExecutorError("staging.stopped")`. The run is recorded as failed, the stage becomes `failed`, and the panel shows "Retry deployment".

Actual behavior:
While a run is in progress, the panel offers only the terminal cancel. It shows the non-terminal `stopStaging` only when the stage is not `in_progress` and `expires_at` is set. The cleanup and safety guarantees hold. The loss is only that staging can never run again for this venture after one click. The UI does warn about this in plain English.

Evidence:
`agent-workspace/apps/web/src/components/run-monitor-panel.tsx:4229-4241` (diff lines) — for `staging === 'in_progress'`, the Stop button calls `cancelStage(ventureId, 'staging')`, with the text "Stopping cancels staging for this venture. It cannot be started again."
`agent-workspace/apps/web/src/components/run-monitor-panel.tsx:4243` (diff line) — `stopStaging` is shown only when `staging !== 'in_progress'`.
`agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py:655-666` (diff lines) — `stop_deployment` is documented as working "whatever the status of its stage".
`agent-workspace/apps/api/src/agent_workspace_api/staging.py:1405-1411` (diff lines) — `_Flow.step` turns a `STOPPED` row into a permanent failure, so the stage becomes `failed` and can be retried.

Required fix:
Make the in-progress Stop button call `stopStaging(ventureId)`, which ends the run as `failed` and keeps Retry available. If a permanent opt-out is still wanted, offer the terminal stage cancel as a separate, explicitly labelled action. Add a panel test asserting that Stop on an in-progress stage calls `/staging/stop` and not `/stages/staging/cancel`.

<!-- review-end -->

Final integration review: status=passed; 0 blocking; 1 non-blocking.

## Out-of-bundle reads
- `agent-workspace/apps/api/src/agent_workspace_api/settings.py` — checked `run_lease_seconds` against how many sequential staging commands one step runs (one worker loop, so the lease cannot be claimed twice)
- `agent-workspace/apps/api/src/agent_workspace_api/sdlc.py` — checked that `latest_log` and `_Flow.venture_dir` use the same resolved `workspace_dir`, and that the SDLC runner inherits the environment while staging uses a stripped one
- `agent-workspace/apps/web/vite.config.ts` — checked that the web app's request Origin matches the default `web_origins` that the new middleware enforces
- `agent-workspace/README.md` — checked how `gh` authenticates (keychain login, not an env token stripped by staging `_environment`) and that `WEB_ORIGINS` is documented
