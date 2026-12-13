<!-- fix-verification-start -->

# Fix verification — ELA-24

## FIR-01 — A stacked PR merged into its own base branch is read as "merged to main", so the next change is built on a main without the delivered product
- Root cause addressed: yes — `change_base` now requests `baseRefName` and returns `main` for a merge into `main`, and otherwise `merged_base` follows the branch chain (`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:539-585`).
- Original scenario now succeeds: yes — with PR #2 merged into `feat/first` and PR #1 open, `gh pr list --head feat/first` finds PR #1 open, so the base is `feat/first` with `stacked=True` and `target_branch: feat/first`, not `main` (`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:569-572`).
- No existing test weakened: yes — the existing merged-into-main and unusable-base tests keep their assertions, and the new cases are added beside them (`agent-workspace/apps/api/tests/test_sdlc.py:1076-1117`).
- Risk not merely relocated: yes — a chain yields `main` only through a merge into `main` made no earlier than the delivery's merge, and a stranded branch fails with `change_request.base_merged_into_stack`; the unchanged merge guard does not watch stacked base branches, but a mid-run merge there takes nothing out of the running change's head.
- Behavioral test present: yes — `agent-workspace/apps/api/tests/test_sdlc.py:1131` (follows the stack to the open branch or to `main`) and `agent-workspace/apps/api/tests/test_sdlc.py:1153` (refuses a lost base, with no session launched).
- Cross-task invariants hold: yes — only the first delivery or a live change is still selected as the base, a non-`main` result still has an open PR as the stacked change description states, and the failure is a permanent error with no fallback to `main`.

Remaining defects: none

Verdict: verified

<!-- fix-verification-end -->

Fix verification: 1 of 1 findings verified.
