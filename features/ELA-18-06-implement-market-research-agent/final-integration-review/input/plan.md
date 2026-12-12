## At a Glance

**What's changing:** The research stage of a venture stops returning a placeholder and runs a real market-research agent. The agent asks a web-search-enabled model about the venture and stores a structured report with competitors, customer hypotheses, risks and a go/no-go call. Every claim is marked as backed by a returned web source or as unverified. A small web panel lets a developer start research for a venture, watch the real run status, read the report with its links, and approve or reject it.

**Solutions:** 1 solution → 1 PR

- **solution** `default` — the research agent, its stored report, the approval guard and the minimal web panel; repos: agent-workspace; prs: 1

**Watch out for:**
- A research run with no `OPENROUTER_API_KEY` now fails on its first attempt with `research.not_configured`. It no longer succeeds with a placeholder. `test_restart.py` changes to expect that failure.
- Research can no longer be approved unless the latest run succeeded and stored a report. Existing tests that reach approved research only through a manual status PATCH will break and need a real (stubbed) run.
- `httpx` moves from a dev dependency to a runtime dependency, so `uv.lock` changes.
- A worker error can now be permanent (no retry). A missing or rejected key fails the run immediately instead of after 3 attempts.
- Each research attempt costs real money on OpenRouter (model tokens plus web search). Transient failures are retried up to `run_max_attempts`.

## Summary / Decision

Keep the existing worker and queue. Wire a dispatching executor in `main.py`: research goes to a new `research.py` module, and every other stage keeps `worker.py#stub_executor`. The research executor reads the venture's name and description by run id. It makes one synchronous `httpx` call to OpenRouter chat completions with the `web` plugin and a strict JSON-schema response. Then it post-processes the model's JSON. A source URL counts only if it exactly matches a `url_citation` annotation that OpenRouter returned. Anything else is dropped and the claim is marked `verified: false`. The server never fetches any URL. The result is stored as one `market_research` artifact per run (schema_version 1), so each run is one version. There is no migration. The worker gains a `PermanentExecutorError` so that configuration and auth failures fail once and are not retried. `workflow.py#record_decision` refuses to approve research without a report from the latest succeeded run, and it records which run was approved. The web part adds one route (`ventures/:id`) and one panel. This is the smallest design that covers AC1–AC5. It adds no new tables, no LLM SDK and no extra abstraction layer.

## Component / Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant Web as WebApp
    participant API as agent_workspace_api
    participant Worker as worker.process_next_job
    participant Research as research.execute
    participant OR as OpenRouter
    participant PG as Postgres

    User->>Web: Start research (ventures/:id)
    Web->>API: POST /ventures/{id}/stages/research/runs
    API->>PG: insert run (queued), stage -> in_progress
    API-->>Web: 202 RunOut
    Worker->>PG: claim run (lease 300s)
    Worker->>Research: executor(RESEARCH, run_id)
    Research->>PG: read venture name/description by run_id
    alt no API key
        Research-->>Worker: PermanentExecutorError(research.not_configured)
        Worker->>PG: run failed (attempt 1), stage failed
    else key present
        Research->>OR: POST /api/v1/chat/completions (plugins web, json_schema)
        OR-->>Research: content JSON + annotations[url_citation]
        Research-->>Worker: [ArtifactDraft market_research]
        Worker->>PG: artifact + run succeeded, stage awaiting_approval
    end
    Web->>API: GET runs / artifacts (poll)
    User->>Web: Approve
    Web->>API: POST /ventures/{id}/stages/research/approve
    API->>PG: guard latest run succeeded + report, stage approved
```

## Files to Change

| File | Action | Why |
|------|--------|-----|
| `agent-workspace/apps/api/src/agent_workspace_api/research.py` | create | Research executor, OpenRouter call, report schema, citation filtering and the dispatching executor factory (AC1–AC3). |
| `agent-workspace/apps/api/src/agent_workspace_api/worker.py` | modify | Add `PermanentExecutorError` and fail permanent errors on first attempt with their fixed code and message. |
| `agent-workspace/apps/api/src/agent_workspace_api/main.py` | modify | Replace `app.state.executor = stub_executor` with the dispatching executor built from settings. |
| `agent-workspace/apps/api/src/agent_workspace_api/settings.py` | modify | Add the bounded research settings and the `SecretStr` OpenRouter key. |
| `agent-workspace/apps/api/src/agent_workspace_api/workflow.py` | modify | Guard research approval on a report from the latest succeeded run, and record the approved run id in the audit details (AC4). |
| `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py` | verify | Runs, artifacts and approve/reject endpoints already exist and need no change (AC1, AC4). |
| `agent-workspace/apps/api/src/agent_workspace_api/models.py` | verify | `Artifact` (unique run_id+kind, `content` Text) holds one report per run, so no migration is needed. |
| `agent-workspace/apps/api/src/agent_workspace_api/schemas.py` | verify | `ArtifactOut` already exposes `run_id` and `content`, and `RunOut` exposes `error_code` and `attempt`. |
| `agent-workspace/apps/api/pyproject.toml` | modify | Move `httpx` from the `dev` group to runtime `dependencies`. |
| `agent-workspace/apps/api/uv.lock` | modify | Regenerate after the dependency move. |
| `agent-workspace/apps/api/.env.example` | modify | Document `OPENROUTER_API_KEY` (empty) and the research settings with their defaults. |
| `agent-workspace/apps/api/tests/test_research.py` | create | Success and failure tests with an `httpx.MockTransport` model stub (AC5). |
| `agent-workspace/apps/api/tests/test_restart.py` | modify | With no key, expect the restarted worker to process the queued research run to `failed` with `research.not_configured`. |
| `agent-workspace/apps/api/tests/test_workflow_api.py` | modify | Approval-guard tests, and fixes for any test that approves research through a PATCH only. |
| `agent-workspace/apps/api/tests/test_worker.py` | modify | Permanent-error test: no requeue, failed at attempt 1. |
| `agent-workspace/apps/web/src/lib/api.ts` | modify | Add clients for start-run, list runs, list artifacts, approve and reject, plus `ApiRun` and `ApiArtifact` types. |
| `agent-workspace/apps/web/src/components/research-panel.tsx` | create | Launch research, poll the real run status, render the report with links and unverified markers, and approve or reject through the API. |
| `agent-workspace/apps/web/src/components/research-panel.test.tsx` | create | Vitest for launch, status, report rendering and approve with a mocked `fetch`. |
| `agent-workspace/apps/web/src/pages/venture-workspace.tsx` | modify | Load the venture from `:id`, navigate there after create, and mount `ResearchPanel` for an API-backed venture. |
| `agent-workspace/apps/web/src/pages/venture-workspace.test.tsx` | modify | Cover loading a venture by route id and showing the panel. |
| `agent-workspace/apps/web/src/App.tsx` | modify | Add the `ventures/:id` route next to `ventures`. |
| `agent-workspace/apps/web/src/routes.test.tsx` | modify | Assert the new route renders (assumed — confirm at build). |
| `agent-workspace/README.md` | modify | Document the research agent, the key, the new route and the failure codes in the `## API` and `## Routes` sections. |

## Verified Implementation Evidence

- agent-workspace/apps/api/src/agent_workspace_api/worker.py:35-177
  - `ArtifactDraft`, `Executor = Callable[[StageKind, uuid.UUID], list[ArtifactDraft]]`, `stub_executor`, `valid_drafts`. The except branch keeps only `type(error).__name__` and requeues while `run.attempt < settings.run_max_attempts`.
  - Tech Lead can size the permanent-error change. It is the `except` branch plus the requeue condition in the finalize transaction.
- agent-workspace/apps/api/src/agent_workspace_api/main.py:15-40
  - One `app.state.executor = stub_executor` is used for all stages. `run_worker` reads `app_state.executor`.
  - The single wiring point for the dispatching executor.
- agent-workspace/apps/api/src/agent_workspace_api/settings.py:1-15
  - Snake_case fields, `SecretStr` for `database_url`, `env_file=".env"`, `run_lease_seconds=300`, `run_max_attempts=3`.
  - The naming convention for the new settings, and the lease bound for the timeout.
- agent-workspace/apps/api/src/agent_workspace_api/workflow.py:26-230
  - `GATED_STAGES` includes research. `APPROVED` is terminal and `STARTABLE` excludes it, so approved research cannot be rerun. `record_decision` checks only `AWAITING_APPROVAL`, and `transition_stage` allows `IN_PROGRESS→AWAITING_APPROVAL` for any actor.
  - This is where the approval guard goes, and it shows the PATCH bypass is real.
- agent-workspace/apps/api/src/agent_workspace_api/models.py (Venture, Artifact, Run, StageKind)
  - `Venture.name` String(200), `description` Text nullable. `Artifact` unique (`run_id`,`kind`), `kind` String(50), `content` Text. `Run.error_code` String(100), `error_message` String(500). `StageKind.RESEARCH` is the first pipeline stage.
  - No migration is needed. The report fits `content`, and the error codes fit the column lengths.
- agent-workspace/apps/api/tests/test_restart.py:76-89
  - Real server with the worker on expects the research run `succeeded` and the stage `awaiting_approval`. The server inherits `os.environ`, as `test_health.py#running_server` shows.
  - Must change, and must pin `OPENROUTER_API_KEY=""` so a developer's key never triggers a real call.
- agent-workspace/apps/web/src/App.tsx:1-32 and apps/web/src/lib/api.ts:1-90
  - Route `ventures` has no `:id`. `api.ts` has `ApiRequestError`, `parseError` (envelope `error.code`), `createVenture` and `getVenture`.
  - The new clients mirror `getVenture` and `parseError`.
- OpenRouter public docs `docs/guides/features/plugins/web-search.md` and `GET /api/v1/models` (fetched 2026-12-12)
  - `plugins: [{"id":"web","max_results":N,"search_prompt":...}]` (max_results default 5). Citations arrive as `choices[0].message.annotations[] = {type:"url_citation", url_citation:{url,title,content,start_index,end_index}}`. `openai/gpt-5.4-mini` is listed with `structured_outputs` and `response_format` supported.
  - Pins the request and response contract below.

## Implementation Steps

1. **Dependencies.** In `apps/api/pyproject.toml`, move `httpx==0.29.0` from `[dependency-groups].dev` to `[project].dependencies`, then run `uv lock`.
2. **Settings** (`settings.py#Settings`, matching the existing snake_case and `SecretStr` style):
   - `openrouter_api_key: SecretStr | None = None` (an empty string counts as missing)
   - `research_model: str = "openai/gpt-5.4-mini"`
   - `research_timeout_seconds: float = Field(120, gt=0, le=240)`
   - `research_max_output_tokens: int = Field(4000, ge=500, le=16000)`
   - `research_max_search_results: int = Field(5, ge=1, le=10)`
   - Add a `model_validator` that rejects `research_timeout_seconds >= run_lease_seconds`, because there is no lease heartbeat.
3. **Permanent errors** (`worker.py`):
   - Add `class PermanentExecutorError(Exception)` with `code: str` (≤100) and a fixed safe `message: str` (≤500).
   - In the `except` branch, set `error_code = error.code` and `permanent = True` when the error is a `PermanentExecutorError`.
   - In finalize, requeue only when `not permanent and run.attempt < settings.run_max_attempts`. Otherwise set `FAILED` and the stage to `FAILED`, and use `error.message` instead of `"The stage executor failed."`.
   - Leave `Executor` and `stub_executor` unchanged, so the existing worker test fakes keep working.
4. **OpenRouter call** (`research.py#call_openrouter(settings, venture_input, transport=None) -> (content: str, citations: list[Citation])`):
   - Request: `POST https://openrouter.ai/api/v1/chat/completions` with `Authorization: Bearer <key>` and `Content-Type: application/json`. Body:
     - `{"model": settings.research_model, "messages": [{"role":"system","content": SYSTEM_PROMPT}, {"role":"user","content": <JSON of name+description>}], "plugins": [{"id":"web","max_results": settings.research_max_search_results, "search_prompt": SEARCH_PROMPT}], "max_tokens": settings.research_max_output_tokens, "response_format": {"type":"json_schema","json_schema":{"name":"market_research","strict":true,"schema": MODEL_OUTPUT_SCHEMA}}}`.
     - `SEARCH_PROMPT` replaces the default "cite as markdown links" prompt. It tells the model to put source URLs only in `source_urls` fields.
   - Response used: `choices[0].message.content` (a JSON string) and `choices[0].message.annotations[]` where `type == "url_citation"`, taking `url_citation.url` and `.title`.
   - Use `httpx.Client(timeout=settings.research_timeout_seconds, transport=transport)`. Never follow redirects to other hosts, and make no other HTTP calls.
   - Status mapping:
     - 400, 401, 402, 403 and 404 raise `PermanentExecutorError("research.provider_rejected", "The research provider rejected the request.")`.
     - 408, 429, 5xx, `httpx.TimeoutException`/`httpx.TransportError`, or a body without `choices[0].message` raise `ResearchProviderError` (retried, recorded as `executor.ResearchProviderError`).
     - Never log the response body or the key.
5. **Report building** (`research.py#build_report(run_id, venture_input, content, citations, model) -> dict`):
   - Parse `content` with pydantic models (`ModelOutput`). On a JSON or validation failure raise `ResearchOutputError` (retried).
   - Model output shape: `competitors[{name, summary, source_urls[], uncertainty|null}]`, `customer_hypotheses[{statement, source_urls[], uncertainty|null}]`, `risks[{statement, severity: low|medium|high, source_urls[], uncertainty|null}]`, `recommendation{decision: go|no_go|insufficient_evidence, rationale, source_urls[], uncertainty|null}`, `missing_data[str]`.
   - Cap each list at 10 items, each string at 2000 characters and each `source_urls` list at 10.
   - Citation set: annotation URLs with an `http`/`https` scheme and length ≤ 2000, deduplicated. Compare after `strip()` and removing a trailing `/`.
   - For each item, keep only the `source_urls` that are in the citation set and set `verified = bool(kept)`. Dropped URLs are discarded and never fetched.
   - If the citation set is empty, add `"No web sources were returned for this run."` to `missing_data`. If any of the three lists is empty, add a `"No <section> identified."` entry.
   - Strip `"\x00"` from every string, including the venture snapshot.
   - Output: `{"schema_version":1, "run_id", "generated_at", "model", "input":{"name","description"}, "competitors", "customer_hypotheses", "risks", "recommendation", "missing_data", "sources":[{"url","title"}]}`.
6. **Executor** (`research.py#make_executor(settings, session_factory, transport=None) -> Executor`):
   - Return a closure. For `kind != StageKind.RESEARCH` it delegates to `stub_executor`.
   - For research:
     - (a) If there is no key, raise `PermanentExecutorError("research.not_configured", "OPENROUTER_API_KEY is not set, so research cannot run.")` before any I/O.
     - (b) In a short read-only `session_factory()` session, load `Run → Stage → Venture` for `run_id` (name, description).
     - (c) Call the model, build the report, and return `[ArtifactDraft("market_research", f"Market research: {name}"[:200], None, json.dumps(report))]`.
7. **Wiring** (`main.py#create_app`): `app.state.executor = make_executor(settings, app.state.session_factory)`, and drop the `stub_executor` import if it is no longer used there.
8. **Approval guard** (`workflow.py#record_decision`):
   - When `stage.kind == StageKind.RESEARCH` and the decision is `APPROVED`, select the latest run for the stage (`created_at desc, id desc`).
   - Unless it is `RunStatus.SUCCEEDED` and has an `Artifact(kind="market_research")`, raise `ApiError(409, "research.report_missing", "Research can only be approved with a report from a succeeded run.")`.
   - For all decisions on a stage that has a latest run, add `"run_id": str(run.id)` to the `APPROVAL_RECORDED` details.
   - Reject stays allowed without a report, so a stage that was PATCHed by hand can still be moved on.
9. **Tests (API).**
   - Write `tests/test_research.py` (see the Test Plan), using the existing Postgres fixtures and `process_next_job(session_factory, make_executor(settings, session_factory, httpx.MockTransport(handler)), settings)`.
   - Update `test_restart.py`: pass `env={..., "OPENROUTER_API_KEY": ""}`, wait for `"failed"`, and assert `attempt == 1`, `error_code == "research.not_configured"` and stage `failed`.
   - Find tests that approve research after a PATCH to `awaiting_approval` (`grep -n "awaiting_approval" apps/api/tests`). Run a stubbed research job first so a report exists. Add a small helper if several tests need it.
10. **Web client** (`lib/api.ts`): add `ApiRun` and `ApiArtifact` types that mirror `schemas.py#RunOut` and `#ArtifactOut`. Add `startStageRun`, `listRuns`, `listArtifacts`, `approveStage` and `rejectStage` (body `{decided_by, comment?}`), each using `parseError`.
11. **Research panel** (`components/research-panel.tsx`, `ResearchPanel({ventureId})`):
    - A "Start research" button. While the latest run is `queued` or `running`, poll `listRuns` every 2s. Stop polling on a terminal status or unmount.
    - Show `status`, `attempt` and `error_code`.
    - Parse the latest `market_research` artifact's `content`. Show each section, render `verified` sources as `<a href rel="noopener noreferrer" target="_blank">` only for `http(s)` URLs, and label unverified items "Unverified". List `missing_data`.
    - Approve and reject buttons call the API and show `ApiRequestError.message` on a 409.
12. **Page and route.**
    - In `App.tsx`, add `<Route path="ventures/:id" element={<VentureWorkspacePage />} />`.
    - In `venture-workspace.tsx`, read `useParams().id`. When present, call `getVenture` and set `apiVentureId`. After `createVenture` succeeds, `navigate(`/ventures/${id}`)`. Render `<ResearchPanel ventureId={apiVentureId} />` when `apiVentureId` is set.
    - Leave the fixture-driven sections as they are (assumed — confirm at build how this fits the existing refresh state).
13. **Docs.** Add the key and settings to `.env.example` and `README.md` (`## API`, `## Routes`). Run `ruff`, `mypy`, `pytest`, `vitest` and the README design-status test.

## Test Plan

| Test | Expected |
|------|----------|
| `test_research_success_persists_report_and_awaits_approval` (MockTransport returns content plus 2 `url_citation`s) | Run `succeeded` at attempt 1. Stage `awaiting_approval`. One artifact `kind=market_research` whose content has `schema_version==1`, an input snapshot, all 4 sections and `sources` == the citations (AC1, AC2, AC4). |
| `test_research_drops_uncited_urls_and_marks_unverified` | A claim that cites a URL not in the annotations has it removed and `verified=false`. A cited claim keeps the URL with `verified=true` (AC3). |
| `test_research_no_citations_marks_all_unverified` | Every item has `verified=false`, and `missing_data` holds the no-sources note (AC3). |
| `test_research_rejects_non_http_citation` | A `javascript:` or `ftp:` annotation URL is excluded from `sources` and never counts as verified. |
| `test_research_request_shape` | A single request goes to `https://openrouter.ai/api/v1/chat/completions` with the Bearer header, `model`, `plugins[0].id=="web"`, `max_results`, `max_tokens` and `response_format.type=="json_schema"`. No other host is called. |
| `test_research_without_key_fails_permanently` | The transport is never called. Run `failed` at attempt 1 with `research.not_configured`. Stage `failed`. No artifacts (AC5). |
| `test_research_provider_401_fails_permanently` | `research.provider_rejected`, no retry, stage `failed`. |
| `test_research_provider_500_and_timeout_are_retried` | The run is requeued with `executor.ResearchProviderError` and `attempt` 1, and fails after `run_max_attempts` (AC5). |
| `test_research_invalid_model_json_is_retried` | `executor.ResearchOutputError`, requeued. |
| `test_research_strips_nul_characters` | Content with `\x00` persists without a database error, and the stored strings have no NUL. |
| `test_non_research_stage_uses_stub` | The `make_executor` output for `prd` equals the `stub_executor` output, and the transport is not called. |
| `test_permanent_executor_error_not_requeued` (test_worker) | A fake that raises `PermanentExecutorError` gives `FAILED` at attempt 1 with its code and message. |
| `test_approve_research_without_report_conflicts` (test_workflow_api) | PATCH to `awaiting_approval` and then approve gives 409 `research.report_missing`, and the stage stays `awaiting_approval`. |
| `test_approve_research_with_report_records_run` | Approve gives 200 and stage `approved`. The `approval_recorded` event details hold `run_id` (AC4). |
| `test_restart` (modified) | The restarted worker claims the queued run and finishes it `failed`, `research.not_configured`, attempt 1. |
| Settings validation | `research_timeout_seconds >= run_lease_seconds` raises a validation error. |
| `research-panel.test.tsx` | Start posts to the runs endpoint. Status text follows mocked runs from queued to succeeded. The report shows a link for verified items and an "Unverified" label otherwise. Approve posts to approve and shows a 409 message (AC1, AC3, AC4). |
| `venture-workspace.test.tsx`, `routes.test.tsx` | `/ventures/:id` loads the venture through `getVenture` and renders the research panel. |

## Risks / Open Questions

| Risk | Mitigation |
|------|------------|
| AC3 decision: what counts as "verifiable". | Decision: only URLs in OpenRouter `url_citation` annotations count. A model-typed URL is never trusted or fetched (no SSRF surface). Rejected: fetching URLs to check them, because that adds a network surface and latency. **Open question:** may unverified items stay in the report? Assumed yes, clearly labelled. |
| AC5 decision: tests must not need an LLM secret. | Decision: inject an `httpx.MockTransport` into `make_executor`. CI never sets a key. `test_restart` pins `OPENROUTER_API_KEY=""` so a developer's exported key is never used. |
| `test_restart.py` expected research to succeed with a placeholder. | Decision: no placeholder is presented as research. The test now asserts a permanent failure at attempt 1. It still proves that a queued run is claimed after a restart. **Open question:** does the developer want a `research_executor=stub` dev switch instead? Rejected for now because it lets a placeholder pass as research. |
| Approval guard breaks existing tests that reach approved research by PATCH only. | **Validation step:** run `grep -n "awaiting_approval\|/approve" apps/api/tests` at build and add a stubbed research run (worker plus `make_executor` with a MockTransport, or a seeded succeeded run plus artifact). |
| The guard is research only. A PATCH to `awaiting_approval` is still allowed for PRD and architecture. | This is intentional scope (the spec covers research only). Rejecting a stage without a report stays allowed. **Open question:** should the guard extend to all gated stages later? |
| `response_format: json_schema` combined with `plugins: web` is not explicitly documented together. | (assumed — confirm at build) Pydantic validation is the real gate, and parse failures are retried. **Validation step:** one manual run with a real key. Fallback: drop `response_format` and parse the content. |
| Citation annotations may point into a JSON string, or be missing for some engines. | Matching is by URL only and ignores `start_index`/`end_index`. An empty citation set means every item is unverified and noted in `missing_data`. |
| HTTP status semantics (402 credits, 429 rate limit, a 200 with an `error` body). | (assumed — confirm at build) 400/401/402/403/404 are permanent. Everything else, and a body without `choices`, is retried. |
| No lease heartbeat. A slow model call could outlive the 300s lease and be reclaimed while still running. | `research_timeout_seconds` is limited to 240 and must be below `run_lease_seconds`. `httpx` timeouts apply per phase, so total time can exceed this in rare cases. A stale finalize is already discarded (`process_next_job` attempt check). |
| Cost of retries: each attempt pays for search and tokens. | Bounded by `run_max_attempts` (3), `max_tokens` and `max_results`. Permanent errors are not retried. |
| NUL characters in model output would make the finalize commit fail and leave the run `running` until the lease expires. | Strip `\x00` from every string in `build_report`, and test it. |
| The venture description is untrusted text placed into the prompt (prompt injection). | Local use only, no tools beyond search, output limited to a strict schema, and no URL fetching. Accepted for the MVP. |
| Venture data is read after the claim, so a concurrent PATCH could change the name. | The report snapshots the input it actually used (`input`), so the version is self-describing. |
| "Versioned evidence artifacts" interpretation. | Decision: one run is one version. Each run stores its own `market_research` artifact (unique per run) with `schema_version:1`, and `list_artifacts` returns all versions. Approved research cannot be rerun (`STARTABLE` excludes `approved`). No migration. |
| Default model id may change or be withdrawn. | `openai/gpt-5.4-mini` is listed on the public `/api/v1/models` with structured outputs (checked 2026-12-12). It can be overridden through `RESEARCH_MODEL`. **Validation step:** re-check the list at build. |
| `routes.test.tsx` or `readme-design-status.test.ts` may assert the exact route list or README sections. | (assumed — confirm at build) Update the tests and README together. |

## Rollback / Config notes

- **setting** `OPENROUTER_API_KEY` — `SecretStr`, optional; research fails with `research.not_configured` when unset; envs: dev; rollback: unset (research then fails clearly).
- **setting** `RESEARCH_MODEL` — default `openai/gpt-5.4-mini`; envs: dev; rollback: revert to the default.
- **setting** `RESEARCH_TIMEOUT_SECONDS` — default 120, range (0, 240], must be < `RUN_LEASE_SECONDS`; envs: dev; rollback: revert to 120.
- **setting** `RESEARCH_MAX_OUTPUT_TOKENS` — default 4000, range 500–16000; envs: dev; rollback: revert to 4000.
- **setting** `RESEARCH_MAX_SEARCH_RESULTS` — default 5, range 1–10; envs: dev; rollback: revert to 5.
- No schema migration. Reports use the existing `artifacts` table.
- Rollback: revert the PR. Stored `market_research` artifacts stay readable as plain artifacts. Research stages that failed with `research.not_configured` can be restarted (`failed` is startable).

## Out of Scope

- The PRD, architecture, sdlc_run, staging and change_request stages keep `stub_executor`.
- Fetching, crawling or checking any URL on the server side.
- Authentication or authorization, and per-user approval identity beyond `decided_by`.
- A lease heartbeat or an async worker rewrite.
- A new table or column for report versions or approval-to-run links. The audit details carry `run_id` instead.
- Guarding manual PATCH transitions for stages other than research.
- Replacing the fixture-driven parts of the venture workspace UI.
- Streaming responses, the `openrouter:web_search` server tool, cost tracking and multi-model fallback.