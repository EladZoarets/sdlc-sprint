<!-- review-start -->

# Final integration review — ELA-23

Status: passed

## Findings

### FIR-01 — SDLC cost part is reported complete although sessions without a result event are silently left out
ID: FIR-01
Severity: non-blocking
Tasks involved: T-01, T-02
Files involved: `agent-workspace/apps/api/tests/idea_to_staging.py`, `agent-workspace/apps/api/src/agent_workspace_api/sdlc.py`, `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py`

Scenario:
A live run reaches the SDLC stage. One Claude session (for example a planning session that is killed, hits its timeout, or crashes) ends without writing a stream-json `result` event. One of two things then happens. (a) Inside the same run, the planning loop launches a new session (`launch_count += 1`), and `run.attempt` stays 1. (b) The run fails, a person starts a new `sdlc_run`, and `resume_for` continues the same `SdlcExecution`. That new run also has `attempt == 1`. The later sessions finish and report costs, and the stage ends `approved`. The report then calls `cost_metrics`. That function reads `run-monitor.sdlc.total_cost_usd`, which is the sum over the sessions that reported a cost. It sees a non-null value and `attempt == 1` on every `sdlc_run` row, so it publishes `parts_usd.sdlc` and `total_usd` as numbers, and `cost_recorded` is `passed`.

Expected behavior:
AC3 and AC5 apply here: the report must not present an incomplete number as the actual agent cost, and must not mark an unverified check as passed. The document stages already follow this rule. Their part becomes `unavailable` when any run has a null cost or was retried (`attempt != 1`). The SDLC part should follow the same rule. It should be `unavailable` unless every launched session is known to have reported a cost.

Actual behavior:
The SDLC part is treated as complete whenever at least one session reported a cost and no `sdlc_run` row has `attempt > 1`. The sessions that reported nothing are dropped without any signal. `total_usd` is then too low, yet it appears as a real number, and `cost_recorded` shows `passed`. The overall live verdict cannot be `passed` today, because `linear_issue_exists` is always `not_verified`. Even so, the per-check row and the metric are wrong. They will drive the verdict once a Linear check exists.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:147-150` — `total_cost_usd` returns `sum(costs.values())` over only the sessions that reported a cost. Its docstring says "What the finished sessions reported".
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:597-605` — `last_result` adds a cost only when a `result` event with a valid `total_cost_usd` exists. A session without one adds nothing.
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:485-499` — in the planning loop, a new session can start in the same run (`launch_count += 1`) without a new worker attempt.
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:234-245` — `resume_for` lets a new run continue the same execution, so its costs dict carries sessions from earlier runs.
`agent-workspace/apps/api/tests/idea_to_staging.py:745-750` — `complete = cost is not None and all(run["attempt"] == 1 for run in runs)`. It never compares reported sessions with launched sessions, and it does not require a single `sdlc_run`.
`agent-workspace/apps/api/tests/idea_to_staging.py:943` — `cost_recorded` passes whenever `total_usd != UNAVAILABLE`.
`agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py:250` — the monitor shows only the sum. Nothing tells a consumer how many sessions are missing from it.

Required fix:
Expose completeness from the API, then use it in the report. In `sdlc.py`, add a helper that says whether every entry in `plugin_state["sessions"]` (each launched log name) has a key in `plugin_state["costs"]`, and return it on `MonitorSdlcOut` (for example `cost_complete: bool`). In `cost_metrics`, mark `parts_usd["sdlc"]` as `UNAVAILABLE` unless `cost_complete` is true. If changing the API is out of scope, take the conservative report-only fix instead: treat the SDLC part as `UNAVAILABLE` when more than one `sdlc_run` exists, and label the number as a lower bound. Add a mock test in which one SDLC session writes no result event and assert that `cost_recorded` is not `passed`.

<!-- review-end -->

Final integration review: status=passed; 0 blocking; 1 non-blocking.
