You are the integration-reviewer agent for feature ELA-16.

FEATURE_FOLDER:    /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-16-04-implement-existing-agent-and-venture-b210511f/worktree/features/ELA-16-04-implement-existing-agent-and-venture
SERVICE_REPO_ROOT: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-16-04-implement-existing-agent-and-venture-b210511f/worktree/features/ELA-16-04-implement-existing-agent-and-venture/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-16-04-implement-existing-agent-and-venture
REVIEW_MODE:       initial

REVIEWER_HINT:     Resource cleanup/disposal semantics changed. Input validation logic changed. Inspect unchanged callers and lifecycle paths for ownership, reentrancy, lock scope, retry, and cleanup assumptions. Inspect unchanged callers and trust boundaries for assumptions about input shape, where validation happens, and what is logged or exposed. Follow specific symbols into the service repository when necessary.

Read your input bundle per your system prompt's "Paths — HARD RULE" section, and produce your result exactly per your system prompt's Output section.

---
RESPONSE_PATH: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-16-04-implement-existing-agent-and-venture-b210511f/worktree/features/ELA-16-04-implement-existing-agent-and-venture/final-integration-review/auto-deep-review.md

Write your COMPLETE result for this invocation directly to RESPONSE_PATH using the Write tool, in the exact format your system prompt's Output section specifies. Do not repeat that content in your final message — the orchestrator reads it from RESPONSE_PATH, not from your response.

Your final message to the orchestrator MUST be ONLY this JSON ACK (no more than 512 bytes, no other text):
{"status":"completed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-16-04-implement-existing-agent-and-venture-b210511f/worktree/features/ELA-16-04-implement-existing-agent-and-venture/final-integration-review/auto-deep-review.md"}

If you cannot write the file, return instead:
{"status":"failed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-16-04-implement-existing-agent-and-venture-b210511f/worktree/features/ELA-16-04-implement-existing-agent-and-venture/final-integration-review/auto-deep-review.md","error":"<short reason>"}
