<!-- fix-verification-start -->

# Fix verification — ELA-22

## FIR-01 — Cancel racing a failing `start()` step leaks containers with no TTL, and the stage can never be redeployed to clean them up
- Root cause addressed: yes — `_Flow.cleanup_if_stopped` (`agent-workspace/apps/api/src/agent_workspace_api/staging.py:219-238`) is now reached from `save()`, from `record_failure` for cancelled runs (line 278) and from the generic `except Exception` branch (line 621), and it removes by container name whether or not `expires_at` was cleared.
- Original scenario now succeeds: yes — a cancel during the relay `run` followed by a failing `network connect` now goes rollback, sees `STOPPED`/`CANCELLED`, issues `rm -f app relay` and `network rm`, commits `STOPPED` and re-raises; if removal fails the row gets `FAILED` with `expires_at=now`, which the reaper selects (lines 231-237, 179-188).
- No existing test weakened: yes — the existing cancel, retry, failed-deploy and lease-exhaustion tests read in `agent-workspace/apps/api/tests/test_staging.py` still assert exact phases, `expires_at` values, commands and counts (no pre-fix diff was available to compare line by line).
- Risk not merely relocated: yes — every way a step can end after creating containers (success or poll through `save()`, `PermanentExecutorError`, any other exception on an early or last attempt) now checks for the cancellation.
- Behavioral test present: yes — `agent-workspace/apps/api/tests/test_staging.py:755` (failing `network connect` and `docker port`, 1 and 3 attempts), with the permanent-failure path at line 776 and the failed-removal reaper path at line 795.
- Cross-task invariants hold: yes — the generic error is still re-raised for retry or recorded as `staging.step_failed`, and the new `POST /ventures/{venture_id}/staging/stop` (`agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py:176-187`) is covered by the same `STOPPED` check during an in-progress step (`test_staging.py:870`).

Remaining defects: none

Verdict: verified

<!-- fix-verification-end -->

Fix verification: 1 of 1 findings verified.
