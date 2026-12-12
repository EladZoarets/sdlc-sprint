<!-- review-start -->

# Final integration review — ELA-18

Status: passed

## Findings

### FIR-01 — Web citations for the default model are unproven, and the search engine is not pinned
ID: FIR-01
Severity: non-blocking
Tasks involved: T-01, T-02
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/research.py`, `agent-workspace/apps/api/src/agent_workspace_api/settings.py`, `agent-workspace/apps/web/src/components/research-panel.tsx`

Scenario:
A user starts research with a real key and the default `openai/gpt-5.4-mini`. The request sends the `web` plugin without an `engine`, together with a strict JSON response format and a prompt that forbids links outside `source_urls`. From general knowledge of OpenRouter, not checked here (no network access), OpenAI models default to the provider's native search. Native search may ignore `search_prompt` and `max_results`, and may emit `url_citation` annotations only for inline citations, which a JSON-only answer does not contain.

Expected behavior:
The completion carries `url_citation` annotations, so supported claims keep their links and the panel shows them (AC3). `RESEARCH_MAX_SEARCH_RESULTS` bounds the search.

Actual behavior:
This is unproven. All API tests stub the completion with annotations. If real responses carry none, the run still succeeds and can be approved, but `sources` is empty and every claim in the panel reads "Unverified". The report does mark this in `missing_data`, so nothing false is presented as sourced. Plan assumption A-02 (`response_format` with the web plugin) is also unconfirmed. The 400 resend and pydantic validation cover a rejected request, but neither detects missing annotations. A-03 (status mapping) affects only whether a failure is retried, so the feature does not depend on it to work.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/research.py:155` — the `plugins` entry sets `id`, `max_results` and `search_prompt`, and no `engine`. Sources come only from annotations (`research.py:200-205`, `_sources` at `research.py:223`).

Required fix:
Set `"engine": "exa"` in the web plugin entry, assert it in `test_research_request_shape`, and do one run with a real key to confirm that `sources` is not empty.

### FIR-02 — API shutdown now waits for an in-flight model call
ID: FIR-02
Severity: non-blocking
Tasks involved: T-01
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/main.py`, `agent-workspace/apps/api/src/agent_workspace_api/worker.py`

Scenario:
The developer stops or reloads the API while the worker thread is inside the research call. The lifespan cancels the asyncio task and disposes the engine, but the `asyncio.to_thread` thread keeps running. The event loop's executor shutdown then waits for it.

Expected behavior:
Shutdown is prompt, or the delay is known to the operator. The run is recorded or reclaimed once.

Actual behavior:
With the earlier stub executor, shutdown was immediate. It can now take up to about the research timeout (120 s by default) before the thread finalizes the run. A forced kill instead leaves the run `running` until the 300 s lease expires, and the reclaimed attempt is billed again.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/main.py:27-31` — `worker.cancel()` followed by `engine.dispose()`. `agent-workspace/apps/api/src/agent_workspace_api/worker.py:199-201` — the job runs in `asyncio.to_thread`, which cancellation does not stop.

Required fix:
Document the delay and the re-billing on forced kill in the README. No code change is needed for the MVP.

<!-- review-end -->

## Out-of-bundle reads
- `agent-workspace/apps/api/src/agent_workspace_api/workflow.py` — checked the state transitions around the approval guard
- `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py` — checked the run and artifact ordering the web panel relies on
- `agent-workspace/apps/api/src/agent_workspace_api/worker.py` — checked retry, lease, cancel and shutdown behavior
- `agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py` — checked (search only) that PATCH cannot bypass the approval gate
- `agent-workspace/apps/api/tests/conftest.py` — checked (search only) that test apps run with the worker disabled
- `agent-workspace/apps/web/src/pages/venture-workspace.tsx` — checked how stage status is mapped from the API

Final integration review: status=passed; 0 blocking; 2 non-blocking.
