<!-- review-start -->

# Final integration review — ELA-16

Status: passed

## Findings

### FIR-01 — In-flight refresh for a previous venture overwrites the stages of a newly created venture
ID: FIR-01
Severity: non-blocking
Tasks involved: T-01, T-02
Files involved: `agent-workspace/apps/web/src/pages/venture-workspace.tsx`, `agent-workspace/apps/web/src/lib/api.ts`

Scenario:
1. The user submits an idea. `createVenture` returns venture A, and `apiVentureId` becomes A.
2. The user clicks "Refresh status". `getVenture(A)` is in flight on `refreshController`, and the button reads "Refreshing…".
3. While that request is still pending, the user fills in the intake form again and submits. The Submit button is enabled because only `submitting` disables it, not `refreshing`. `createVenture` returns venture B. The success handler replaces `venture` with B, sets `apiVentureId` to B and clears `refreshError`. It does not abort `refreshController` and does not reset `refreshing`.
4. The stale `getVenture(A)` call then resolves. Its signal was never aborted, so the handler runs `setVenture(current => ({ ...current, stages: toStages(A.stages) }))`.

Expected behavior:
The timeline for venture B shows B's stages. A response for a venture that is no longer the active one is discarded, and the refresh control goes back to idle for B.

Actual behavior:
B's header, name and log are shown with A's stage statuses. If the stale call fails instead, B shows an error from A's request (for example "Venture not found."). The Refresh button stays disabled until the stale request settles.

Evidence:
`agent-workspace/apps/web/src/pages/venture-workspace.tsx:1168-1176` (diff lines) — the submit success handler sets the new venture and `apiVentureId` but never calls `refreshController.current?.abort()` or `setRefreshing(false)`.
`agent-workspace/apps/web/src/pages/venture-workspace.tsx:1192-1196` (diff lines) — the refresh success handler only checks `controller.signal.aborted` and merges `result.stages` into whatever venture is current, without checking `result.id === apiVentureId`.
`agent-workspace/apps/web/src/pages/venture-workspace.tsx:1275` (diff lines) — Submit is gated only on `submitting`, so a submit can start while a refresh is in flight.
No test in `agent-workspace/apps/web/src/pages/venture-workspace.test.tsx` covers a submit during a pending refresh.

Required fix:
In `handleSubmit`, abort the in-flight refresh before starting the new create: call `refreshController.current?.abort()` and `setRefreshing(false)`, either when the submit starts or in its success handler. Another option is to ignore a refresh result whose `result.id` does not match the venture that is currently shown. Add one test: create a venture, start a refresh that never resolves, submit a second venture, then resolve the first refresh and assert that the second venture's stages are unchanged.

<!-- review-end -->

Final integration review: status=passed; 0 blocking; 1 non-blocking.

## Out-of-bundle reads
- `agent-workspace/apps/api/src/agent_workspace_api/models.py` — checked whether the unchanged `Venture.stages` relationship guarantees the stage order that the refresh rendering relies on (it has no order_by).
- `agent-workspace/apps/api/src/agent_workspace_api/schemas.py` — confirmed that `VentureOut.stages_in_pipeline_order` sorts stages and that `VentureCreate` limits (name 1–200, description ≤5000, strip whitespace) match the client-side `validate`.
- `agent-workspace/apps/web/src/` (Grep for agent links and Outlet) — checked whether the chat page (which has no `key`) can switch agents in place and carry `sent` state across agents. No in-place agent-to-agent navigation path was found.
