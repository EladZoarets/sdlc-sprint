<!-- review-start -->

# Final integration review — ELA-18

Status: changes_required

## Findings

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

### FIR-02 — The research panel ignores the stage state that the API enforces
ID: FIR-02
Severity: non-blocking
Tasks involved: T-01, T-02
Files involved: `agent-workspace/apps/web/src/components/research-panel.tsx`, `agent-workspace/apps/web/src/pages/venture-workspace.tsx`, `agent-workspace/apps/api/src/agent_workspace_api/workflow.py`

Scenario:
A user approves research and reloads `/ventures/:id`. The latest run is still `succeeded`, so the panel again offers "Approve research", "Reject research" and an enabled "Start research". All three now return 409, and nothing in the panel says the research is already approved. After a decision made in the same session, the "Workflow stages" list also keeps the old status until the user presses "Refresh status". Separately, when a rerun is queued or fails, the report of an earlier run stays on screen without saying which run it belongs to.

Expected behavior:
The panel shows the decision state of the research stage and offers only the actions the stage allows (AC1, AC4).

Actual behavior:
Actions are derived only from the latest run status. The panel never reads the stage status and discards the stage returned by approve and reject. The API guards prevent any wrong state change.

Evidence:
`agent-workspace/apps/web/src/components/research-panel.tsx:217` — decision buttons shown whenever `latest.status === 'succeeded'`.
`agent-workspace/apps/web/src/components/research-panel.tsx:186` — `decide` drops the returned `ApiStage`.
`agent-workspace/apps/web/src/components/research-panel.tsx:200` — "Start research" is disabled only for busy, active or loading.
`agent-workspace/apps/web/src/pages/venture-workspace.tsx:269` — the panel receives only `ventureId`, with no stage state and no callback.

Required fix:
Pass the research stage status into the panel and a callback that updates the page's stages after start, decisions and terminal runs. Show the decision buttons only for `awaiting_approval`, disable Start for `approved`, and label a report whose `run_id` differs from the latest run.

<!-- review-end -->

## Out-of-bundle reads
- `agent-workspace/apps/api/src/agent_workspace_api/worker.py` — checked retry, lease and finalize behavior around the new executor.
- `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py` — searched ordering of the run and artifact lists that the panel consumes.
- `agent-workspace/apps/web/src/pages/venture-workspace.tsx` — checked how page state and the panel interact.

Final integration review: status=changes_required; 1 blocking; 1 non-blocking.
