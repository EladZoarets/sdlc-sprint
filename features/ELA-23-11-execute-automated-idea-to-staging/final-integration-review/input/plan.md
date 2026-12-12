## At a Glance

**What's changing:** We add a repeatable test that takes one idea through the whole pipeline (research, PRD, architecture, SDLC build and staging) by calling the API the way the UI does, then writes a JSON and Markdown report. The test that runs in CI uses fakes for the AI model, GitHub, git and Docker, so it proves the steps are wired together and nothing more. The report says so. A separate script runs the same flow against a real running API. It does nothing unless you pass an explicit flag, and it waits for a person to approve each stage. Each research, PRD and architecture run now also stores what the AI provider charged for it, so the report can show the real cost.

**Solutions:** 1 solution → 1 PR

- **solution** `default` — one end-to-end test with its report, the opt-in live script, per-run cost recording and extra UI route checks; repos: agent-workspace; prs: 1

**Watch out for:**
- New database migration `0006_run_cost` adds a nullable `cost_usd` column to `runs`. It is additive, and the API returns one new field on each run.
- The live script has real side effects: model spend, new GitHub repos, Linear issues and Docker builds of generated code. It needs `--live`, refuses any test database, and never approves, rejects or cancels a stage. Nobody runs it without the developer's explicit go-ahead.
- A green CI run proves orchestration only. Real PR, staging and Linear checks stay "not verified" in mock mode by design.
- The UI checks run in jsdom, not in a real browser. The test names say this.

## Summary / Decision

Build one HTTP driver plus a report builder (`apps/api/tests/idea_to_staging.py`) and use it in two places. The first is a pytest module that runs in CI: it uses `TestClient`, `httpx.MockTransport` for OpenRouter and the staging smoke check, a composite fake `ProcessRunner`, and calls `process_next_job` to step the worker. The second is a standalone live script (`apps/api/tests/live_idea_to_staging.py`) that drives a running API over `httpx.Client`. The report only uses evidence from public GET endpoints in `routes/workflow.py`. Every check carries `mode: mock|live` and `status: passed|failed|not_verified`. Overall status is `passed` only when every check passed, so a mock run always shows live integration as `not_verified`. For AC3 cost, the change is kept local: OpenRouter usage cost is parsed in `openrouter.py#post_chat` and added to a new nullable `runs.cost_usd` with an atomic SQL increment. SDLC cost keeps coming from `sdlc.py#total_cost_usd`. An unknown cost is reported as `unavailable` and never as 0. The existing fake runners are reused through composition rather than refactored. The new files follow the repo's flat `tests/` layout because tests import each other directly, as in `from test_research import ...`.

## Component / Sequence Diagram

```mermaid
sequenceDiagram
    participant Driver as idea_to_staging driver
    participant API as agent-workspace API
    participant Worker as process_next_job
    participant Approver
    Driver->>API: POST /ventures (idea)
    loop research, prd, architecture
        Driver->>API: POST /{id}/stages/{kind}/runs (Idempotency-Key)
        Driver->>Worker: step until run terminal (mock) / poll GET runs (live)
        Driver->>Approver: await approval
        alt mock mode
            Approver->>API: POST /{id}/stages/{kind}/approve (decided_by=e2e-mock-reviewer)
        else live mode
            Approver->>API: poll GET /{id}/stages/{kind}/approvals until a human decides
        end
    end
    Driver->>API: POST /{id}/stages/sdlc_run/runs, then staging runs (self-approve)
    Driver->>API: GET runs, artifacts, approvals, events, sdlc-execution, run-monitor
    Driver-->>Driver: build report.json + report.md (mode + status per check)
```

## Files to Change

| File | Action | Why |
|------|--------|-----|
| `agent-workspace/apps/api/src/agent_workspace_api/openrouter.py` | modify | Ask for usage accounting, parse `usage.cost`, return it with the message, and add `record_run_cost` (AC3). |
| `agent-workspace/apps/api/src/agent_workspace_api/research.py` | modify | Record the research call's cost on its run (AC3). |
| `agent-workspace/apps/api/src/agent_workspace_api/prd.py` | modify | Record the PRD call's cost on its run (AC3). |
| `agent-workspace/apps/api/src/agent_workspace_api/architecture.py` | modify | Record the architecture call's cost on its run (AC3). |
| `agent-workspace/apps/api/src/agent_workspace_api/models.py` | modify | Add nullable `Run.cost_usd` so cost is persisted per run (AC3). |
| `agent-workspace/apps/api/migrations/versions/0006_run_cost.py` | create | Additive migration for `runs.cost_usd`, mirroring the `0005_staging_deployments.py` style. |
| `agent-workspace/apps/api/src/agent_workspace_api/schemas.py` | modify | Expose `cost_usd` on `RunOut` so the E2E reads cost through a public GET (AC2/AC3). |
| `agent-workspace/apps/api/tests/idea_to_staging.py` | create | Shared HTTP driver, evidence collector, report model and JSON/Markdown renderer for mock and live use (AC1, AC2, AC3, AC5). |
| `agent-workspace/apps/api/tests/test_idea_to_staging.py` | create | Mock E2E run in CI plus unit tests for the report rules and the live-script guards (AC1, AC2, AC3, AC5). |
| `agent-workspace/apps/api/tests/live_idea_to_staging.py` | create | Opt-in live runner against a running API that waits for human approvals and verifies links itself (AC1, AC5). |
| `agent-workspace/apps/api/tests/test_research.py` | modify | Cover cost recorded, cost missing (stays null) and malformed cost being ignored. |
| `agent-workspace/apps/web/src/routes.test.tsx` | modify | Add jsdom checks for every screen: English/LTR document attributes and working navigation, labelled "not a real browser" (AC4). |
| `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py` | verify | Endpoint shapes the driver depends on (runs, approve, artifacts, approvals, events, sdlc-execution, run-monitor) and `API_ACTOR`. |
| `agent-workspace/apps/api/src/agent_workspace_api/worker.py` | verify | `process_next_job` signature and `WORKER_ACTOR`. Also check whether the run row is locked while the executor runs. |
| `agent-workspace/apps/api/src/agent_workspace_api/sdlc.py` | verify | `total_cost_usd` stays the source of SDLC cost. Mirror its cost guard. |
| `agent-workspace/apps/api/tests/test_sdlc.py` | verify | Reuse `FakeRunner`, `Venture.session_succeeds` and the approval helpers without changing them. |
| `agent-workspace/apps/api/tests/test_staging.py` | verify | Reuse the staging `FakeRunner` without changing it. |
| `agent-workspace/apps/api/tests/conftest.py` | verify | `client`/`session_factory`/`TRUNCATE` fixtures, and the default test DB name that the live guard must refuse. |
| `agent-workspace/apps/api/tests/test_migrations.py` | verify | Head-schema assertions still hold after `0006`. Update them only if a column list is pinned. |
| `agent-workspace/apps/api/src/agent_workspace_api/settings.py` | verify | `.env` loading from cwd, which drives the mock-mode env isolation. |
| `agent-workspace/.github/workflows/ci.yml` | verify | Mock E2E runs under the existing `npm test` → `uv run pytest`. No CI change. |
| `agent-workspace/apps/web/index.html` | verify | `lang="en"`/`dir="ltr"` source that the new AC4 check reads. |

## Verified Implementation Evidence

- agent-workspace/apps/api/src/agent_workspace_api/openrouter.py:1-110
  - What was verified: `post_chat(key, body, timeout, transport) -> Message` parses only `choices`. No usage or cost is read. It retries once without `response_format` on 400.
  - Why it matters: this is the single place to capture cost for all three model stages.
- agent-workspace/apps/api/src/agent_workspace_api/models.py:195-235
  - What was verified: `Run` has `started_at`, `finished_at`, `attempt` and error fields, and no cost column. `Approval.decided_by` is a string.
  - Why it matters: the migration target, plus the source for duration and the human-intervention count.
- agent-workspace/apps/api/src/agent_workspace_api/schemas.py:90-140
  - What was verified: `RunOut` fields. `MonitorSdlcOut` has `total_cost_usd`, `product_prs`, `sprint_prs` and `linear_issues`. `SdlcExecutionOut` has `pr_urls` and `linear_issues`.
  - Why it matters: the report reads PR, issue and SDLC cost evidence only from these public shapes.
- agent-workspace/apps/api/src/agent_workspace_api/research.py:125-275
  - What was verified: `make_executor(settings, session_factory, transport, *, runner)` dispatches by `StageKind`. The research `execute` closure has `run_id` and `session_factory`, and calls `post_chat` with no DB session open.
  - Why it matters: cost can be recorded right after `post_chat` in a short independent transaction.
- agent-workspace/apps/api/tests/conftest.py:1-95
  - What was verified: the default `test_database_url` is `.../agent_workspace_test`, the autouse fixture TRUNCATEs every table, and `app` uses `Settings(database_url=..., worker_enabled=False)`.
  - Why it matters: the live guard refuses `_test` databases. The mock E2E steps the worker manually.
- agent-workspace/apps/api/tests/test_sdlc.py:50-110,252-272
  - What was verified: `FakeRunner` (git, gh repo/api/pr view, spawns, `on_spawn`) and how the `approved_venture`/`venture` fixtures wire `Venture.session_succeeds`.
  - Why it matters: the SDLC leg of the composite runner reuses this as is.
- agent-workspace/apps/api/tests/test_staging.py:70-130
  - What was verified: the staging `FakeRunner` handles docker, `gh pr view` (state, headRefOid), `gh repo clone` and git checkout/rev-parse. `address` is "127.0.0.1:49200".
  - Why it matters: it overlaps the SDLC fake on `gh pr view`/`repo clone`, so the composite switches delegate by phase instead of merging.
- agent-workspace/apps/web/src/routes.test.tsx:22-28,600-670
  - What was verified: the `routes` array, the `English and left-to-right text` describe block, and the `it.each(routes)` check for RTL characters.
  - Why it matters: AC4 extends this file and does not add a browser dependency.

## Implementation Steps

1. **Cost capture (AC3).** In `openrouter.py`, add `_Usage(cost: float | None)` to `_Completion` as an optional `usage`. Make `post_chat` return a small `ChatResult(message, cost_usd)` dataclass, or add `cost_usd` next to `Message`. Pick whichever needs fewer call-site edits. Add `"usage": {"include": True}` to the request body inside `post_chat` (assumed: this is OpenRouter's usage-accounting switch; confirm at build). Accept the cost only if it is a finite number ≥ 0 and not a bool, mirroring the guard in `sdlc.py` where `total_cost_usd` is collected.
2. Add `record_run_cost(session_factory, run_id, cost)` in `openrouter.py`. It runs one `UPDATE runs SET cost_usd = COALESCE(cost_usd, 0) + :cost WHERE id = :run_id` in its own transaction and does nothing when the cost is None. Retried attempts therefore add up and nothing reads before writing.
3. Call `record_run_cost` straight after a successful `post_chat` in `research.py` (inside `execute`, which has `run_id`), and in `prd.py#run_prd` and `architecture.py#run_architecture` (assumed: both have `run_id`/`session_factory` in scope; confirm at build). Call it before parsing the output, so a failed parse still keeps the spend.
4. Add `cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))` to `Run`. Create `0006_run_cost.py` (revision `0006_run_cost`, down_revision `0005_staging_deployments`). `upgrade` adds the column and `downgrade` drops it. Add `cost_usd: float | None` to `RunOut`.
5. **Driver and report (`tests/idea_to_staging.py`).** Define `Check(name, ac, mode, status, evidence, note)`, `Step(name, checks)` and `Report(mode, steps, metrics, verdict)`. The driver functions take any `httpx.Client` (`TestClient` is one):
   - `create_idea(client, name, description)`
   - `run_stage(client, venture_id, kind, wait)`: POST a run with an `Idempotency-Key` unless an active or succeeded run already exists for this cycle, then call `wait(run_id)`.
   - `approve_stage(...)`, injected as an approver strategy.
   - `collect_evidence(client, venture_id)`: reads every GET listed in the diagram and walks `events` pages.
6. Report rules (AC5):
   - Overall verdict is `passed` only when every check is `passed`. A missing piece of evidence makes its check `not_verified` and never `passed`.
   - In mock mode every URL (PR, staging, Linear) is written as plain text with "(fake, not a link)" and is never a Markdown link.
   - In live mode a URL becomes a link only after the live script confirms it is reachable.
   - Live-only checks (PR exists on GitHub, staging URL reachable, Linear issue exists) are always `not_verified` in mock mode.
   - The Markdown header states the mode, and in mock mode says "proves orchestration only".
7. Metrics (AC3):
   - Duration: per-run `finished_at - started_at`, plus the span from the first run start to the last run finish.
   - Cost: research, PRD and architecture from `RunOut.cost_usd`, and SDLC from `run-monitor` `total_cost_usd`. Any null part is `unavailable`, and the total is `partial` when parts are missing or `unavailable` when every part is.
   - Manual interventions: approvals whose `decided_by` is not `WORKER_ACTOR`, plus `API_ACTOR` events of manual kinds (reject, cancel, status PATCH, artifact version edit). The self-approved SDLC and staging stages are excluded, so the count is derived (assumed: exact event type names; confirm at build).
8. **Mock E2E (`tests/test_idea_to_staging.py`).**
   - Set up an isolation fixture: `monkeypatch.chdir(tmp_path)` so no `.env` loads, set `OPENROUTER_API_KEY=test-key`, `SDLC_EXECUTION_ENABLED=true`, `SDLC_GITHUB_OWNER=pilot-owner` and `SDLC_WORKSPACE_DIR=tmp_path`, and delete any other provider keys. Build the executor with `make_executor(Settings(_env_file=None, database_url=...), session_factory, httpx.MockTransport(handler), runner=PilotRunner())`.
   - Add a tripwire: monkeypatch `subprocess.Popen` and `httpx.HTTPTransport.handle_request` to raise, so any real process or network call fails the test.
   - `PilotRunner` delegates `__getattr__` to `test_sdlc.FakeRunner` until the test switches it to `test_staging.FakeRunner` just before POSTing the staging run. The staging fake's `prs` is seeded from the `pr_urls` returned by `GET sdlc-execution`.
   - The MockTransport handler answers chat completions by `response_format.json_schema.name`, using the canned replies in `test_research`/`test_prd`/`test_architecture`, and includes `usage.cost`. It also answers the smoke check against `127.0.0.1:49200`.
   - The test steps the worker with `process_next_job(session_factory, executor, settings, now)` and moves `now` past `next_poll_at` for the SDLC polling. It wires `on_spawn = Venture(...).session_succeeds` the way the `venture` fixture does.
9. Assertions in the mock E2E:
   - AC1: every stage reached its terminal approved or live state.
   - AC2: event transitions per stage, artifacts for research, PRD and architecture, `pr_urls` not empty, `linear_issues` present or else `not_verified`, smoke passed.
   - AC3: cost parts are numbers, duration ≥ 0, interventions = 3.
   - AC5: report files exist, every check is `mode == "mock"`, live-only checks are `not_verified`, `report.md` has no `](http`, and the overall verdict is not `passed`.
10. **Live script (`tests/live_idea_to_staging.py`).** Arguments: `--live` (required), `--api-url` (required), `--web-url`, `--idea-name`, `--idea-description`, `--report-dir` (default `~/.agent-workspace/e2e-reports/<utc-ts>`) and `--approval-timeout-minutes`. Run as `cd apps/api && uv run python tests/live_idea_to_staging.py --live --api-url ...`. Guards, in order:
    - (a) Without `--live`, exit 2 before any HTTP call.
    - (b) Refuse, with exit 3, when `Settings().database_url` (the same `.env` the local API uses) equals `TEST_DATABASE_URL` or its database name ends with `_test`.
    - (c) Use a `LiveClient(httpx.Client)` whose `request` raises `RefusedAction` for any path ending in `/approve`, `/reject` or `/cancel`, or any PATCH to a stage. The live approver only polls `GET approvals`, prints the UI link, and waits for a human decision up to the timeout. On timeout the step is `failed` and the run stops.
    - (d) Verify links: a staging URL passes on HTTP 2xx. A PR passes when `GET https://api.github.com/repos/{owner}/{repo}/pulls/{n}` returns 200 (with optional `GITHUB_TOKEN`). Linear stays `not_verified` (no client in scope).
    - (e) Always write the report, including after a failure.
11. **UI (AC4).** In `routes.test.tsx`:
    - Add `describe('jsdom route checks (not a real browser)')`.
    - Assert that `index.html` read from disk has `lang="en"` and `dir="ltr"` (assumed: vitest's node fs access with a path relative to `import.meta.url`; confirm at build).
    - Add `/tasks`, `/ventures` and `/ventures/<id>` to `routes` if they are missing (assumed: confirm the list).
    - For each primary nav link in `Layout`, click it and assert the page heading changes and `NotFoundPage` is not shown.
12. Run `npm run lint`, `npm run typecheck` and `npm test` locally. Do not run the live script.

## Test Plan

| Test | Expected |
|------|----------|
| `test_idea_to_staging_mock_run` (AC1/AC2) | Idea → research/PRD/architecture approved → SDLC run done → staging live with a smoke pass, all checked via public GETs |
| Mock run with real-call tripwire | No `Popen` or real `HTTPTransport` call happens. Any attempt fails the test |
| Mock report metrics (AC3) | Duration ≥ 0. Cost parts are numbers from the mocked `usage.cost` and SDLC result. Interventions = 3 |
| Report: missing evidence | A check with no evidence is `not_verified`, never `passed`. Overall verdict is not `passed` |
| Report: mock URLs (AC5) | `report.md` has no Markdown link for fake PR or staging URLs. Live-only checks are `not_verified` with `mode: mock` |
| Report: cost unknown | A null `cost_usd` is shown as `unavailable`. The total is `partial` or `unavailable`, never 0 |
| Live script without `--live` | Exit 2. MockTransport sees zero requests |
| Live script with a `_test` database | Exit 3 before any request |
| `LiveClient` POST `/approve` / `/reject` / `/cancel` | Raises `RefusedAction`. No request is sent |
| Live approver polling (MockTransport) | Returns once `GET approvals` shows a human decision. Times out → step `failed` |
| Live link verification (MockTransport) | 2xx → `passed` with a link. 404 or error → `not_verified` as plain text |
| `test_research`: cost recorded | `runs.cost_usd` equals `usage.cost`. A retried attempt adds to it |
| `test_research`: no / negative / NaN / bool cost | `runs.cost_usd` stays null |
| `test_migrations` head checks | Pass with `0006` applied, and downgrade drops the column |
| `routes.test.tsx` jsdom checks (AC4) | `index.html` is en/ltr. Every route renders English with no RTL characters. Nav links reach their screens |

## Risks / Open Questions

| Risk | Mitigation |
|------|------------|
| The live script spends money, creates GitHub repos and Linear issues, and builds untrusted code | Requires `--live`, never collected by pytest, and never run by build or QA. **Open question:** the developer approves any live run explicitly and separately. |
| The live guard cannot see the database the running API really uses | The guard checks the local `.env` and `TEST_DATABASE_URL`, plus the `_test` name rule. **Validation:** the unit test covers the default test URL. **Open question:** expose a database marker from the API later? Out of scope here because it would leak information. |
| An approval sent on the user's behalf | `LiveClient` blocks the approve, reject and cancel paths at the transport layer, and the live approver only reads. The guard has its own unit test. |
| The worker may hold the run row lock while the executor runs, so the cost `UPDATE` could block (assumed: not held; confirm at build) | **Validation:** the `test_research` cost test would hang or deadlock. **Fallback:** return the cost with the drafts and have the worker write it in its success transaction. |
| `usage.include` / `usage.cost` shape at OpenRouter (assumed) | A missing or invalid cost becomes `unavailable` and never fails the run. **Validation:** an opt-in live run shows a non-null cost. |
| After research approval the PRD run may start on its own (`approved_venture` relies on `await_approval`) | `run_stage` POSTs only when no active or succeeded run exists for the cycle. A 409 from `uq_runs_stage_id_active` is treated as "already running". |
| Staging may need a merged PR or a specific PR state | The test seeds the staging fake from the SDLC `pr_urls`. **Validation:** the mock run reaches the `live` phase. If it does not, set the state the staging code needs (assumed). |
| Overlapping fakes (`gh pr view`, `repo clone`) | Switch delegation by phase instead of merging, so the existing tests are untouched. A full merge was rejected as churn across two suites. |
| Degenerate metrics: run not started or finished, zero runs, events across many pages | Duration `null` → `unavailable`. Evidence is read through every `next_cursor` page. Zero approvals → interventions 0 with a `not_verified` note in live mode. |
| SDLC has never run against real claude, gh or Linear | Mock mode cannot prove it, so live-only checks stay `not_verified` until an approved live run. |
| AC3 decision | Cost is stored per run in `runs.cost_usd` with an atomic increment. A JSON field on the artifact or audit event was rejected because failed attempts would lose their spend and the UI would show cost as content. |
| AC4 decision | Extend the jsdom tests and label them "not a real browser". Adding Playwright was rejected as a new dependency and needs a browser in CI. |
| AC5 decision | A three-state status per check with a strict verdict. Mock URLs are never links. |
| Test location | The flat `tests/` folder (not `tests/e2e/`) matches the sibling-import convention (`from test_research import ...`) and keeps `pytest tests/...` and mypy working without `sys.path` changes. |

## Rollback / Config notes

- **migration_data** `runs.cost_usd` — nullable `Numeric(12,6)` added by `0006_run_cost`; no backfill (older runs read `unavailable`); envs: dev,staging,prod; rollback: `alembic downgrade 0005_staging_deployments` drops the column, then revert the PR.
- **setting** `TEST_DATABASE_URL` — read by the live script only to refuse the test database; no new setting added; envs: dev; rollback: none needed.
- No feature flag. The mock E2E runs under the existing `npm test`. The live script is gated by the `--live` CLI flag, not by configuration.
- The API response adds one nullable field (`RunOut.cost_usd`). Older clients ignore it.

## Out of Scope

- Running the live script in this delivery. It needs the developer's explicit approval.
- Playwright or other real-browser UI automation, and visual checks.
- A Linear API client for live issue verification. It stays `not_verified`.
- A persisted manual-intervention counter. The count is derived from approvals and audit events.
- Refactoring or merging the existing `FakeRunner` classes in `test_sdlc.py` and `test_staging.py`.
- Showing cost in the web UI.
- CI workflow changes and any scheduled live runs.
## Decisions after test planning (binding)

- The report has a fixed list of required checks. A required check that was never produced (empty or aborted run) is `not_verified`, and the overall result is `passed` only when every required check is present and `passed`.
- "Manual intervention count" lists what it counts (approvals, plus api-actor retries, cancels and stage changes), each with its events.
- Live mode: a reachable PR or a 2xx staging URL is reported as exactly that ("exists", "reachable"), never as a verified PR content or a working app.
- A cost total with any unknown part is reported as `unavailable` with the known subtotal beside it, never as the total.
- AC4: the report has a UI-check row that is `not_verified` unless the web test results were actually supplied to it; it is labelled jsdom, not a real browser.
