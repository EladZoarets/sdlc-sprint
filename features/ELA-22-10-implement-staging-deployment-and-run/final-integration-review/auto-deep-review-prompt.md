You are the integration-reviewer agent for feature ELA-22.

FEATURE_FOLDER:    /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run
SERVICE_REPO_ROOT: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-22-10-implement-staging-deployment-and-run
REVIEW_MODE:       initial

REVIEWER_HINT:     Authentication-sensitive code changed. Resource cleanup/disposal semantics changed. Concurrency or locking semantics changed. Configuration, schema, or contract semantics changed. Code that deletes, removes, or purges data changed. Idempotency semantics changed. Input validation logic changed. Path or workspace resolution semantics changed. Persisted or cached state semantics changed. A public API wrapper or thin dispatch layer changed. Retry or backoff semantics changed. Secret or credential handling changed. Logging near sensitive values changed. Shared-state read/write or publish semantics changed. Inspect unchanged callers and trust boundaries for assumptions about input shape, where validation happens, and what is logged or exposed. Inspect unchanged callers and lifecycle paths for ownership, reentrancy, lock scope, retry, and cleanup assumptions. Inspect producers and consumers for versioning, defaults, missing fields, compatibility, and persistence assumptions. Inspect unchanged downstream consumers for assumptions about state location, persistence, resume/reconciliation, and producer-consumer contracts. Inspect unchanged callers, wrappers, compatibility assumptions, defaults, and error handling. Follow specific symbols into the service repository when necessary.

Read your input bundle per your system prompt's "Paths — HARD RULE" section, and produce your result exactly per your system prompt's Output section.

---
RESPONSE_PATH: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/final-integration-review/auto-deep-review.md

Write your COMPLETE result for this invocation directly to RESPONSE_PATH using the Write tool, in the exact format your system prompt's Output section specifies. Do not repeat that content in your final message — the orchestrator reads it from RESPONSE_PATH, not from your response.

Your final message to the orchestrator MUST be ONLY this JSON ACK (no more than 512 bytes, no other text):
{"status":"completed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/final-integration-review/auto-deep-review.md"}

If you cannot write the file, return instead:
{"status":"failed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/final-integration-review/auto-deep-review.md","error":"<short reason>"}
