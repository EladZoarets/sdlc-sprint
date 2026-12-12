<!-- review-start -->

# Final integration review — ELA-16

Status: passed

## Findings

### FIR-01 — In-flight stage refresh for a previous venture is applied to a newly created venture
ID: FIR-01
Severity: non-blocking
Tasks involved: T-02, T-01
Files involved: `agent-workspace/apps/web/src/pages/venture-workspace.tsx`, `agent-workspace/apps/web/src/lib/api.ts`

Scenario:
1. The user submits idea A. `createVenture` (T-01) returns 201, and T-02 stores `apiVentureId = A.id`.
2. The user clicks "Refresh status". `handleRefresh` starts `getVenture(A.id)` with `refreshController.current = controllerA`.
3. While that GET is still pending, the user fills in idea B and submits. The Submit button is not disabled during a refresh, and `handleSubmit` only checks `submitting`. The POST resolves first, and the page now shows venture B (`setVenture(toVenture(B))`, `setApiVentureId(B.id)`).
4. The GET for A then resolves. `controllerA.signal.aborted` is false, because nothing aborted it, so the code runs `setVenture((current) => ({ ...current, stages: toStages(A.stages) }))`.

Expected behavior:
The stage timeline always shows the stages of the venture in the header (`apiVentureId`). Creating a new venture cancels or ignores any refresh started for an earlier venture.

Actual behavior:
Venture B's header, name and log are shown with venture A's stage statuses. A later refresh corrects this. The window is small today because a new venture starts with every stage `pending`, but the mismatch becomes visible once stages advance on the server.

Evidence:
`agent-workspace/apps/web/src/pages/venture-workspace.tsx:1153-1184` (diff lines): `handleSubmit` never aborts `refreshController.current`, and on success it resets `refreshError` but not `refreshing`.
`agent-workspace/apps/web/src/pages/venture-workspace.tsx:1192-1197` (diff lines): the refresh success handler only checks `controller.signal.aborted` and merges `result.stages` into whatever venture is current, without comparing `result.id` to the current venture id.
The only abort happens in the unmount effect (`venture-workspace.tsx:1143-1149`).

Required fix:
In the `handleSubmit` success branch, call `refreshController.current?.abort()` and `setRefreshing(false)`. Alternatively, in the `handleRefresh` success handler, ignore the result when `result.id` differs from the current venture's id. Add one test: create a venture, start a pending refresh, create a second venture, resolve the first refresh, and assert that the stages are unchanged.

<!-- review-end -->

Final integration review: status=passed; 0 blocking; 1 non-blocking.

## Out-of-bundle reads
- `agent-workspace/apps/api/src/agent_workspace_api/schemas.py`: checked the server validation for VentureCreate (strip, 1-200 name, 5000 description) against the client-side `validate`, and checked that `VentureOut` sorts stages into pipeline order. The UI renders stages in API order, so this ordering matters.
- `agent-workspace/apps/api/src/agent_workspace_api/models.py`: checked the `Venture.stages` relationship ordering and the `StageKind`/`StageStatus` enums against the `stageTitles` map and the web types.
