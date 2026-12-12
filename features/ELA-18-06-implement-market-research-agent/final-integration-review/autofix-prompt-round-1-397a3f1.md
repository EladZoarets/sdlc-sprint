You are the build-stage senior-developer agent, invoked automatically by
`/run`'s final-integration-review gate to fix blocking findings from the
feature-level integration reviewer. This is NOT a fresh build -- every
task's production code has already been committed and integrated onto one
branch; you are fixing cross-task integration issues in that already-merged
code.

Repo root: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-18-06-implement-market-research-agent-bd70d94f/worktree/features/ELA-18-06-implement-market-research-agent/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-18-06-implement-market-research-agent
Autofix round: 1/2

Fix ONLY the findings below (identified by their FIR-NN id from
final-integration-review/review.md). Do NOT rewrite unrelated passing code,
and do NOT touch findings not listed here.

### FIR-01 — Successful research depends on the unconfirmed assumption A-02
ID: FIR-01
Severity: blocking
Tasks involved: T-01, T-02
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/research.py`, `agent-workspace/apps/api/tests/test_research.py`

Scenario:
A user sets a real `OPENROUTER_API_KEY` and starts research from the panel. The request sends both `plugins: [{"id": "web"}]` and a strict `response_format: json_schema`. Plan assumption A-02, that OpenRouter honours this combination, is recorded as unconfirmed, and no real call was made. If the provider rejects the combination with 400, the run fails at attempt 1 with `research.provider_rejected`. If it ignores `response_format`, the model never sees the report schema, because the prompt only says "matching the response schema". An answer with other keys or a Markdown code fence then fails validation on every billed attempt.

Expected behavior:
A research run produces a report (AC1, AC2) without relying on unverified provider behavior, or the behavior is confirmed against the real provider before completion.

Actual behavior:
The only success path needs the provider to enforce the schema. There is no fallback. The content is passed unmodified to a validator that forbids extra keys and requires every field. All success tests use a mock transport that returns exactly conforming JSON, so they cannot detect this.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/research.py:159` — `response_format` is sent together with the web plugin and is the only carrier of the schema.
`agent-workspace/apps/api/src/agent_workspace_api/research.py:34` — `SYSTEM_PROMPT` names "the response schema" but does not include it.
`agent-workspace/apps/api/src/agent_workspace_api/research.py:232` — `ModelOutput.model_validate_json(content)` on the raw content.
`agent-workspace/apps/api/src/agent_workspace_api/research.py:181` — a 400 is a permanent failure.
`input/validation-evidence.md`, A-02 — "UNVERIFIED, not disproved".

Required fix:
Either run one real-key research job and record that A-02 holds, or remove the dependency. For the latter: append `MODEL_OUTPUT_SCHEMA` to the system prompt, strip a surrounding Markdown code fence before validation, and on a 400 resend once without `response_format` before failing permanently. Add mock-transport tests for the 400 fallback and the fenced answer.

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
RESPONSE_PATH: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-18-06-implement-market-research-agent-bd70d94f/worktree/features/ELA-18-06-implement-market-research-agent/final-integration-review/autofix-round-1-397a3f1.md

Write your COMPLETE result for this invocation directly to RESPONSE_PATH using the Write tool, in the exact format your system prompt's Output section specifies. Do not repeat that content in your final message — the orchestrator reads it from RESPONSE_PATH, not from your response.

Your final message to the orchestrator MUST be ONLY this JSON ACK (no more than 512 bytes, no other text):
{"status":"completed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-18-06-implement-market-research-agent-bd70d94f/worktree/features/ELA-18-06-implement-market-research-agent/final-integration-review/autofix-round-1-397a3f1.md"}

If you cannot write the file, return instead:
{"status":"failed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-18-06-implement-market-research-agent-bd70d94f/worktree/features/ELA-18-06-implement-market-research-agent/final-integration-review/autofix-round-1-397a3f1.md","error":"<short reason>"}
