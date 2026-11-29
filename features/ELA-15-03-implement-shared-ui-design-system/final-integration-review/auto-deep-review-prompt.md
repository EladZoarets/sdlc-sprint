You are the integration-reviewer agent for feature ELA-15.

FEATURE_FOLDER:    /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-15-03-implement-shared-ui-design-system-fc58ba23/worktree/features/ELA-15-03-implement-shared-ui-design-system
SERVICE_REPO_ROOT: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-15-03-implement-shared-ui-design-system-fc58ba23/worktree/features/ELA-15-03-implement-shared-ui-design-system/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-15-03-implement-shared-ui-design-system
REVIEW_MODE:       initial

REVIEWER_HINT:     Resource cleanup/disposal semantics changed. Path or workspace resolution semantics changed. Inspect unchanged callers and lifecycle paths for ownership, reentrancy, lock scope, retry, and cleanup assumptions. Inspect unchanged downstream consumers for assumptions about state location, persistence, resume/reconciliation, and producer-consumer contracts. Follow specific symbols into the service repository when necessary.

Read your input bundle per your system prompt's "Paths — HARD RULE" section, and produce your result exactly per your system prompt's Output section.

---
RESPONSE_PATH: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-15-03-implement-shared-ui-design-system-fc58ba23/worktree/features/ELA-15-03-implement-shared-ui-design-system/final-integration-review/auto-deep-review.md

Write your COMPLETE result for this invocation directly to RESPONSE_PATH using the Write tool, in the exact format your system prompt's Output section specifies. Do not repeat that content in your final message — the orchestrator reads it from RESPONSE_PATH, not from your response.

Your final message to the orchestrator MUST be ONLY this JSON ACK (no more than 512 bytes, no other text):
{"status":"completed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-15-03-implement-shared-ui-design-system-fc58ba23/worktree/features/ELA-15-03-implement-shared-ui-design-system/final-integration-review/auto-deep-review.md"}

If you cannot write the file, return instead:
{"status":"failed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-15-03-implement-shared-ui-design-system-fc58ba23/worktree/features/ELA-15-03-implement-shared-ui-design-system/final-integration-review/auto-deep-review.md","error":"<short reason>"}
