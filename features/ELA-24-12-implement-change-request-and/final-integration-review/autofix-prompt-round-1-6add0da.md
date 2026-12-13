You are the build-stage senior-developer agent, invoked automatically by
`/run`'s final-integration-review gate to fix blocking findings from the
feature-level integration reviewer. This is NOT a fresh build -- every
task's production code has already been committed and integrated onto one
branch; you are fixing cross-task integration issues in that already-merged
code.

Repo root: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-24-12-implement-change-request-and-18c1b280/worktree/features/ELA-24-12-implement-change-request-and/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-24-12-implement-change-request-and
Autofix round: 1/2

Fix ONLY the findings below (identified by their FIR-NN id from
final-integration-review/review.md). Do NOT rewrite unrelated passing code,
and do NOT touch findings not listed here.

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

Contract guard: spec.md's acceptance criteria are authoritative, not the
findings or the tests. Never fix a finding by swallowing or downgrading an
error the spec requires to propagate, or by adding a fallback the spec
forbids. You may edit tests, but a passing test is not justification --
do not loosen, remove, or invert an assertion or exception check to match new
behavior. If a finding's suggested fix conflicts with an acceptance
criterion, keep the criterion, fix the finding another way, and say so.

Test scope for this dispatch only: you were not given a `/build` task file,
so no task `tests:` list restricts you here. If, and only if, a finding
above (or the prior verification round above) genuinely requires it, you
may add targeted regression tests proving the specific FIR-NN scenario is
fixed -- never tests unrelated to the findings above. This exception is
scoped to this final integration review autofix dispatch only; it does not
change what a normal `/build` task may test.

Directive: Address every finding above. Stage your changes (`git add`) but
do NOT commit -- the orchestrator creates the `fix(integration-review):`
commit after you finish.

---
RESPONSE_PATH: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-24-12-implement-change-request-and-18c1b280/worktree/features/ELA-24-12-implement-change-request-and/final-integration-review/autofix-round-1-6add0da.md

Write your COMPLETE result for this invocation directly to RESPONSE_PATH using the Write tool, in the exact format your system prompt's Output section specifies. Do not repeat that content in your final message — the orchestrator reads it from RESPONSE_PATH, not from your response.

Your final message to the orchestrator MUST be ONLY this JSON ACK (no more than 512 bytes, no other text):
{"status":"completed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-24-12-implement-change-request-and-18c1b280/worktree/features/ELA-24-12-implement-change-request-and/final-integration-review/autofix-round-1-6add0da.md"}

If you cannot write the file, return instead:
{"status":"failed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-24-12-implement-change-request-and-18c1b280/worktree/features/ELA-24-12-implement-change-request-and/final-integration-review/autofix-round-1-6add0da.md","error":"<short reason>"}
