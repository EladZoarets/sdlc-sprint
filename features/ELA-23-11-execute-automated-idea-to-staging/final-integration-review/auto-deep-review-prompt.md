You are the integration-reviewer agent for feature ELA-23.

FEATURE_FOLDER:    /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-23-11-execute-automated-idea-to-staging-0be626e4/worktree/features/ELA-23-11-execute-automated-idea-to-staging
SERVICE_REPO_ROOT: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-23-11-execute-automated-idea-to-staging-0be626e4/worktree/features/ELA-23-11-execute-automated-idea-to-staging/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-23-11-execute-automated-idea-to-staging
REVIEW_MODE:       initial

REVIEWER_HINT:     Authorization-sensitive code changed. Database schema or transaction semantics changed. Code that deletes, removes, or purges data changed. Idempotency semantics changed. Input validation logic changed. Persisted or cached state semantics changed. Retry or backoff semantics changed. Secret or credential handling changed. Shared-state read/write or publish semantics changed. Inspect unchanged callers and trust boundaries for assumptions about input shape, where validation happens, and what is logged or exposed. Inspect unchanged downstream consumers for assumptions about state location, persistence, resume/reconciliation, and producer-consumer contracts. Inspect unchanged callers and lifecycle paths for ownership, reentrancy, lock scope, retry, and cleanup assumptions. Follow specific symbols into the service repository when necessary.

Read your input bundle per your system prompt's "Paths — HARD RULE" section, and produce your result exactly per your system prompt's Output section.

---
RESPONSE_PATH: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-23-11-execute-automated-idea-to-staging-0be626e4/worktree/features/ELA-23-11-execute-automated-idea-to-staging/final-integration-review/auto-deep-review.md

Write your COMPLETE result for this invocation directly to RESPONSE_PATH using the Write tool, in the exact format your system prompt's Output section specifies. Do not repeat that content in your final message — the orchestrator reads it from RESPONSE_PATH, not from your response.

Your final message to the orchestrator MUST be ONLY this JSON ACK (no more than 512 bytes, no other text):
{"status":"completed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-23-11-execute-automated-idea-to-staging-0be626e4/worktree/features/ELA-23-11-execute-automated-idea-to-staging/final-integration-review/auto-deep-review.md"}

If you cannot write the file, return instead:
{"status":"failed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-23-11-execute-automated-idea-to-staging-0be626e4/worktree/features/ELA-23-11-execute-automated-idea-to-staging/final-integration-review/auto-deep-review.md","error":"<short reason>"}
