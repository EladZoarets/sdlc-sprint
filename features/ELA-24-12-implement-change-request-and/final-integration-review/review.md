<!-- review-start -->

# Final integration review — ELA-24

Status: changes_required

## Findings

### FIR-01 — A stacked PR merged into its own base branch is read as "merged to main", so the next change is built on a main without the delivered product
ID: FIR-01
Severity: blocking
Tasks involved: T-02, T-03
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/sdlc.py`, `agent-workspace/apps/api/src/agent_workspace_api/change_request.py`, `agent-workspace/apps/api/src/agent_workspace_api/staging.py`

Scenario:
1. The first delivery opens product PR #1 (head `feat/first`, base `main`). It is never merged, because the app never merges.
2. Change 1 is submitted and approved. `change_base` finds PR #1 OPEN and returns `feat/first`. The spec gets `target_branch: feat/first`, and the plugin opens PR #2 with base `feat/first`. Change 1 goes live, so it becomes the latest delivery (`live_at` set).
3. A person does the normal thing with a stack and merges PR #2 into `feat/first`. PR #2 is now MERGED, PR #1 is still OPEN, and `main` has neither the first delivery nor change 1.
4. Change 2 is submitted and approved. Run 2 provisions and `change_base` picks change 1's execution (T-03's live-delivery rule). Its only product PR, #2, is MERGED, so `heads` is empty, `mergedAt` is set, and the base becomes `"main"`. Nothing is stacked and no `target_branch` is written.
5. The plugin builds change 2 on bare `main`. `run_staging` then deploys change 2's PR head, a product with no first delivery and no change 1, and `complete_change` marks it `live` with a passing smoke test.

Expected behavior:
A change is built on code that contains every delivery before it (plan §Implementation Steps 3: "None open but one merged: base = `main`" only holds when the merge went into `main`; binding decision: "Only a change that reached live on staging (or the first delivery) is a base"). If the previous delivery's PR was merged into a branch other than `main`, the change should use that branch or the open PR that now holds it, or stop with a permanent error. It must not silently fall back to `main`.

Actual behavior:
Any merged product PR counts as "the base is `main`". With stacking, a merged change PR almost always merged into the previous delivery's branch, not into `main`. So the feature's own stacking design reliably produces this case, and staging then replaces the working product with one that is missing earlier deliveries. The merge guard does not catch it either. `check_merges` compares only the `main` SHAs and the execution's own `pr_urls`. Merging PR #2 into `feat/first` while change 2 is running moves neither, so the plan's promise that a merge of the stacked-on PR fails the run with the merge guard is true only when that PR targets `main`.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:539-550` — `fields = "state,headRefName,mergedAt"` (no `baseRefName`), and `if any(view["mergedAt"] is not None for view in views): return "main", urls`.
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:398-420` — `check_merges` checks only `self.row.pr_urls` and `main_sha(repo) != base_shas[repo]`. The stacked base branch is not watched.
`agent-workspace/apps/api/src/agent_workspace_api/change_request.py:283-300` (`_latest_delivery`) and `sdlc.py` `change_base` both pick the live change as the base, whatever its PR's merge target.
`agent-workspace/apps/api/src/agent_workspace_api/staging.py` `_Flow.execution` / `open_pull_request` — deploys the change execution's single open PR head, so the wrong base reaches staging.

Required fix:
In `change_base`, also request `baseRefName`. Treat a merged PR as "base = `main`" only when its `baseRefName == "main"`. When a product PR was merged into another branch, either use that branch when the PR that owns it is still open (record `stacked=True`), or raise a permanent `change_request.base_merged_into_stack` that names the branch. Add a test where the previous change's PR is MERGED with `baseRefName` set to the earlier delivery's head, and assert that the base is not `main`.

### FIR-02 — `staging.stop` now covers change runs whatever their step, so a cancel or a manual stop kills work that should survive it
ID: FIR-02
Severity: non-blocking
Tasks involved: T-02, T-03
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/staging.py`, `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py`, `agent-workspace/apps/api/src/agent_workspace_api/change_request.py`

Scenario:
(a) Change N is `deploying` and its staging run is still RESOLVING or BUILDING. The previous delivery's containers are still up and serving staging, because `start()` replaces them only later. The user cancels the change stage. The cancel route sees `DEPLOYING` and schedules `stop_staging(venture_id)`. `stop` selects every non-STOPPED deployment of the venture, which includes the previous live one, and removes the per-venture containers. Staging is now down although the cancelled change never replaced anything. Nothing redeploys the previous version: the staging stage is `approved` (terminal), so the only way back is to submit another change.
(b) Change N is `implementing` (run 2 in SDLC polls, no `StagingDeployment` yet), and the user calls the existing "stop deployment" endpoint to take staging down. The `unrecorded` query now matches CHANGE_REQUEST runs, so `stop` writes a STOPPED deployment for run 2. Hours later the SDLC completes, `run_staging` finds that row, `step()` raises `staging.stopped`, and the change is marked `failed` after a successful build. The same happens to a brief-drafting run: it gets a stray STOPPED deployment row.

Expected behavior:
Cancelling a change before its containers replace the old ones stops only that change's build. The previous live staging stays up, and the accepted limitation covers only a redeploy that already replaced the containers. A manual stop of the current staging does not pre-fail a change run that is still in its SDLC or brief step.

Actual behavior:
Extending `stop`'s run filter to `StageKind.CHANGE_REQUEST` makes it treat every change run as an imminent deployment. The change cancel reuses the venture-wide teardown even during RESOLVING or BUILDING.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/staging.py:157-168` — the `unrecorded` run query now includes `StageKind.CHANGE_REQUEST` runs in any change status and writes a STOPPED deployment for them.
`agent-workspace/apps/api/src/agent_workspace_api/staging.py:169-185` — removes the venture's containers when any non-STOPPED row exists, including the previous live delivery.
`agent-workspace/apps/api/src/agent_workspace_api/staging.py:328-332` — a STOPPED row makes the later staging step fail permanently with `staging.stopped`.
`agent-workspace/apps/api/src/agent_workspace_api/staging.py:469-488` — the old containers are replaced only in `start()`, so before that they still serve the previous version.
`agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py` `cancel` (diff hunk @@ -117) — `stops_staging = change.status == ChangeRequestStatus.DEPLOYING` with no check of the deployment phase.

Required fix:
For a change cancel, stop only the change run's own deployment. Call `_stop_build`, mark that row STOPPED, and remove the containers only if the row reached STARTING or later. In `stop`'s `unrecorded` query, match a CHANGE_REQUEST run only when its change is `deploying`. Recovery exists today (retry re-enters `deploying`, or a new change redeploys), which is why this is non-blocking.

<!-- review-end -->

Final integration review: status=changes_required; 1 blocking; 1 non-blocking.

## Out-of-bundle reads
- `agent-workspace/apps/api/src/agent_workspace_api/staging.py` — checked `stop`, `_Flow.step`/`start`/`record_failure` and `run_staging` to see how the unchanged staging lifecycle treats change runs, whether lease exhaustion is handled, and what happens to the previous deployment's containers.
