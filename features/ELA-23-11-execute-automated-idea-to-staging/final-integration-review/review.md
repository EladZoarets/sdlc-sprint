<!-- review-start -->

# Final integration review — ELA-23

Status: passed

## Findings

### FIR-01 — SDLC cost part is reported as complete when only some sessions reported a cost
ID: FIR-01
Severity: non-blocking
Tasks involved: T-01, T-02
Files involved: `agent-workspace/apps/api/tests/idea_to_staging.py`, `agent-workspace/apps/api/src/agent_workspace_api/sdlc.py`, `agent-workspace/apps/api/src/agent_workspace_api/schemas.py`

Scenario:
A live run reaches the SDLC stage. Within one run attempt (attempt == 1) the SDLC execution spawns several sessions. One session ends without a parseable result event, or with a non-numeric or NaN `total_cost_usd`, so `SdlcSession.last_result` stores no cost for it. The other sessions report a cost. `total_cost_usd(execution)` sums only the stored costs and returns a number. That number reaches `run-monitor.sdlc.total_cost_usd`. `cost_metrics` treats any non-null value with attempt == 1 as complete. The report then prints a definite `total_usd` and marks `cost_recorded` as `passed`.

Expected behavior:
T-02 sets this rule for every cost part: "A part is a number only when every attempt behind it is known to be counted" (`cost_metrics` docstring). T-01 follows it for the model stages, where any attempt without a cost makes the part `unavailable`. AC5 also says unverified work must not be marked as passed. So an SDLC part where some session costs may be missing should be `unavailable`, or at least should not let `cost_recorded` pass.

Actual behavior:
The SDLC part counts as complete whenever at least one session reported a cost. The public API gives no session count to compare against, so the report cannot tell a full sum from a partial one. The report does add a note ("SDLC cost is the sum of what its finished sessions reported"), but the check status is still `passed` and the total is still shown as a definite number.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:147-150` — `total_cost_usd` returns `sum(costs.values())` whenever any session stored a cost. It returns None only when none did.
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:600-604` — a session whose result has no valid `total_cost_usd` is skipped silently, with no "unknown cost" marker.
`agent-workspace/apps/api/tests/idea_to_staging.py:745-750` (diff lines 745-750) — `complete = cost is not None and all(run["attempt"] == 1 ...)` is the only completeness test for the SDLC part.
`agent-workspace/apps/api/tests/idea_to_staging.py:943` (diff line 943) — `cost_recorded` passes whenever `total_usd != UNAVAILABLE`.
`agent-workspace/apps/api/src/agent_workspace_api/schemas.py:133-140` — `MonitorSdlcOut` exposes no session count or count of sessions without a cost.

Required fix:
Smallest fix, in the report module only: treat the SDLC part as a known subtotal and not a complete part. Keep `parts_usd["sdlc"]` as `unavailable` and put the number only in `known_part_subtotals_usd`. Do this until the API can show completeness, so `cost_recorded` cannot pass on an SDLC sum that may be partial. A fuller fix: have `SdlcSession.last_result` record sessions that finished without a valid cost (for example a `costs_unknown` counter in `plugin_state`), expose it on `MonitorSdlcOut`, and make `cost_metrics` require it to be 0.

<!-- review-end -->

Final integration review: status=passed; 0 blocking; 1 non-blocking.

## Out-of-bundle reads
- `agent-workspace/apps/api/src/agent_workspace_api/schemas.py` — checked whether `MonitorSdlcOut` exposes a session count that would let the report tell whether the SDLC cost sum is complete.
