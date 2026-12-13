You are the integration-reviewer agent for feature ELA-24.

FEATURE_FOLDER:    /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-24-12-implement-change-request-and-18c1b280/worktree/features/ELA-24-12-implement-change-request-and
SERVICE_REPO_ROOT: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-24-12-implement-change-request-and-18c1b280/worktree/features/ELA-24-12-implement-change-request-and/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-24-12-implement-change-request-and
REVIEW_MODE:       initial

REVIEWER_HINT:     Authentication-sensitive code changed. Concurrency or locking semantics changed. Database schema or transaction semantics changed. Code that deletes, removes, or purges data changed. Input validation logic changed. A lifecycle or orchestration entry point changed. Path or workspace resolution semantics changed. Persisted or cached state semantics changed. A public API wrapper or thin dispatch layer changed. Retry or backoff semantics changed. Secret or credential handling changed. Shared-state read/write or publish semantics changed. Inspect unchanged callers and trust boundaries for assumptions about input shape, where validation happens, and what is logged or exposed. Inspect unchanged callers and lifecycle paths for ownership, reentrancy, lock scope, retry, and cleanup assumptions. Inspect unchanged downstream consumers for assumptions about state location, persistence, resume/reconciliation, and producer-consumer contracts. Inspect unchanged callers, wrappers, compatibility assumptions, defaults, and error handling. Follow specific symbols into the service repository when necessary.

Read your input bundle per your system prompt's "Paths — HARD RULE" section, and produce your result exactly per your system prompt's Output section.

---
RESPONSE_PATH: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-24-12-implement-change-request-and-18c1b280/worktree/features/ELA-24-12-implement-change-request-and/final-integration-review/auto-deep-review.md

Write your COMPLETE result for this invocation directly to RESPONSE_PATH using the Write tool, in the exact format your system prompt's Output section specifies. Do not repeat that content in your final message — the orchestrator reads it from RESPONSE_PATH, not from your response.

Your final message to the orchestrator MUST be ONLY this JSON ACK (no more than 512 bytes, no other text):
{"status":"completed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-24-12-implement-change-request-and-18c1b280/worktree/features/ELA-24-12-implement-change-request-and/final-integration-review/auto-deep-review.md"}

If you cannot write the file, return instead:
{"status":"failed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-24-12-implement-change-request-and-18c1b280/worktree/features/ELA-24-12-implement-change-request-and/final-integration-review/auto-deep-review.md","error":"<short reason>"}
