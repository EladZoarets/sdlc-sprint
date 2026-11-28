## At a Glance

**What's changing:** The small Node/Fastify API in `apps/api` is replaced by a Python FastAPI service backed by PostgreSQL. The health check works as it does today, on the same port. The new service stores ventures, the pipeline stages of each venture, and three supporting records (artifacts, approvals and runs). It exposes endpoints to create, list, read and update ventures and their stage states. CI gains a Python toolchain and a Postgres database so the new tests run on every PR.

**Solutions:** 1 solution → 1 PR

- **solution** `default` — replace the API service and add the venture data model, endpoints and tests; repos: agent-workspace; prs: 1

**Watch out for:**
- A whole service is swapped out in one PR. Every Fastify file is deleted, and `package-lock.json` is regenerated.
- `apps/api/package.json` stays as a thin wrapper whose scripts call `uv`. The web test imports this file, and root `npm` scripts depend on it. If you delete it, the web test and `npm run dev:api` break.
- `POST /health` changes from 404 to 405, the FastAPI default. The ported test pins the new value.
- Local development now needs Docker, for Postgres, and `uv`. Contributors must run migrations by hand. The app never migrates on startup.
- The stage update endpoint refuses `approved` and `rejected`. Human gate decisions belong to ELA-17.
- The CI guard step must stay the last step. Its tests move from the deleted Node suite into pytest.

## Summary / Decision

Replace `apps/api` with a uv-managed Python 3.12 project. It uses FastAPI, sync SQLAlchemy 2 with psycopg 3, Alembic, pydantic-settings, pytest, ruff and mypy. A shim `apps/api/package.json` keeps the `@agent-workspace/api` name and the `dev`/`lint`/`typecheck`/`test` scripts, so the root workspace scripts, `dev:api` and the web test's import of `apps/api/package.json` keep working (`apps/web/src/app.test.tsx#test_web_and_api_packages_expose_typecheck_and_test_scripts`). The `create_app()` factory mirrors `apps/api/src/app.ts#buildApp`. A `__main__` entrypoint mirrors the `PORT`/`HOST` fallback in `apps/api/src/server.ts`. The Venture, Stage, Artifact, Approval and Run tables use UUID primary keys, named constraints and `varchar` + `CHECK` status columns instead of native PG enums, so ELA-17 can add values without enum DDL. They ship in one reversible Alembic revision. The HTTP surface is the smallest one that meets AC2: venture create/list/get/patch, plus stage list/get/patch-status. Artifact, Approval and Run get schema, ORM models and persistence tests only. Every error uses one envelope, and the validation handler drops `input` values (AC4).

## Component / Sequence Diagram

```mermaid
graph LR
    user(Developer browser)
    web[apps/web Vite dev server]
    api[apps/api FastAPI :3001]
    alembic[Alembic migrations]
    db[(PostgreSQL: ventures, stages, artifacts, approvals, runs)]

    user --> web
    web -- "/api/* proxied, prefix stripped" --> api
    api -- "SQLAlchemy psycopg" --> db
    alembic -- "upgrade head" --> db
```

## Files to Change

| File | Action | Why |
|------|--------|-----|
| `agent-workspace/apps/api/src/app.ts` | delete | Fastify app replaced by the FastAPI `create_app` factory |
| `agent-workspace/apps/api/src/server.ts` | delete | Replaced by the Python `__main__` entrypoint, which keeps the PORT/HOST defaults |
| `agent-workspace/apps/api/test/health.test.ts` | delete | Assertions ported to pytest (`test_health.py`, `test_repo_wiring.py`) |
| `agent-workspace/apps/api/test/ci-workflow.test.ts` | delete | CI-order and guard assertions ported to `test_repo_wiring.py` |
| `agent-workspace/apps/api/tsconfig.json` | delete | No TypeScript left in apps/api |
| `agent-workspace/apps/api/tsconfig.build.json` | delete | No TypeScript build left |
| `agent-workspace/apps/api/.oxlintrc.json` | delete | ruff replaces oxlint for this package |
| `agent-workspace/apps/api/package.json` | modify | Shim: no deps; `dev`/`lint`/`typecheck`/`test`/`migrate` call `uv`, so the root scripts and web test contract survive |
| `agent-workspace/apps/api/pyproject.toml` | create | Python project, pinned deps, ruff/mypy/pytest config |
| `agent-workspace/apps/api/uv.lock` | create | Reproducible Python dependency lock for CI (`uv sync --locked`) |
| `agent-workspace/apps/api/.python-version` | create | Pins Python 3.12 (system python3 is 3.9) |
| `agent-workspace/apps/api/.env.example` | create | Documents `DATABASE_URL`, `PORT`, `HOST`, `TEST_DATABASE_URL` |
| `agent-workspace/apps/api/alembic.ini` | create | Alembic config; the URL comes from settings, not the ini |
| `agent-workspace/apps/api/migrations/env.py` | create | Alembic env that reads `DATABASE_URL` from settings and targets ORM metadata |
| `agent-workspace/apps/api/migrations/script.py.mako` | create | Alembic revision template |
| `agent-workspace/apps/api/migrations/versions/0001_initial_venture_schema.py` | create | AC1 tables, FKs, unique and check constraints, indexes; `downgrade()` drops them |
| `agent-workspace/apps/api/src/agent_workspace_api/__init__.py` | create | Package marker |
| `agent-workspace/apps/api/src/agent_workspace_api/__main__.py` | create | Runs uvicorn with the PORT (fallback 3001) and HOST (default 127.0.0.1) rules from server.ts |
| `agent-workspace/apps/api/src/agent_workspace_api/main.py` | create | `create_app()` factory: routers, exception handlers, engine lifecycle |
| `agent-workspace/apps/api/src/agent_workspace_api/settings.py` | create | pydantic-settings; `database_url` as `SecretStr` so it is never rendered |
| `agent-workspace/apps/api/src/agent_workspace_api/db.py` | create | Engine (`hide_parameters=True`), session factory, `get_session` dependency |
| `agent-workspace/apps/api/src/agent_workspace_api/models.py` | create | Typed SQLAlchemy ORM entities and the naming-convention metadata (AC1) |
| `agent-workspace/apps/api/src/agent_workspace_api/schemas.py` | create | Pydantic request/response models with `extra="forbid"` and length limits (AC2, AC4) |
| `agent-workspace/apps/api/src/agent_workspace_api/errors.py` | create | Error envelope plus validation/HTTP/DB/unhandled exception handlers (AC4) |
| `agent-workspace/apps/api/src/agent_workspace_api/routes/__init__.py` | create | Package marker |
| `agent-workspace/apps/api/src/agent_workspace_api/routes/health.py` | create | `GET /health` → `200 {"status":"ok"}`, no DB dependency |
| `agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py` | create | Venture and stage endpoints (AC2) |
| `agent-workspace/apps/api/tests/conftest.py` | create | Test DB URL, migrate-once session fixture, per-test truncate, app/client fixtures |
| `agent-workspace/apps/api/tests/test_health.py` | create | Ports the health, 404, prefix, factory-independence and real-port tests |
| `agent-workspace/apps/api/tests/test_ventures_api.py` | create | AC2 CRUD tests for ventures and stages |
| `agent-workspace/apps/api/tests/test_persistence.py` | create | AC1/AC3 ORM tests for all five entities, FK cascade, and survival across a process restart |
| `agent-workspace/apps/api/tests/test_migrations.py` | create | AC1/AC3 upgrade, downgrade/upgrade round trip, and model-vs-migration drift check |
| `agent-workspace/apps/api/tests/test_validation_errors.py` | create | AC4 actionable errors with no echoed input or secrets |
| `agent-workspace/apps/api/tests/test_repo_wiring.py` | create | Ports the CI step order, guard behaviour, root workspace and gitignore assertions |
| `agent-workspace/compose.yaml` | create | Local Postgres 16 service for development and tests |
| `agent-workspace/package-lock.json` | modify | Regenerated so the Fastify/tsx/vitest3 tree goes away and `npm ci` passes |
| `agent-workspace/.github/workflows/ci.yml` | modify | Adds setup-uv, a Postgres service and `TEST_DATABASE_URL`; the guard stays last |
| `agent-workspace/.gitignore` | modify | Adds `.venv/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `.mypy_cache/` |
| `agent-workspace/README.md` | modify | Updates the Stack, Prerequisites, Local development, Scripts, API, CI and Project structure sections |
| `agent-workspace/package.json` | verify | Workspaces and aggregate scripts unchanged; `dev:api` still resolves through the shim |
| `agent-workspace/apps/web/src/app.test.tsx` | verify | Still imports `../../api/package.json` and asserts its `typecheck`/`test` scripts |
| `agent-workspace/apps/web/src/lib/api.ts` | verify | `fetchHealth` contract (2xx + `status === 'ok'`) is still met |
| `agent-workspace/apps/web/vite.config.ts` | verify | `/api` proxy to 127.0.0.1:3001 with the prefix stripped is unchanged |

## Verified Implementation Evidence

- agent-workspace/apps/api/src/app.ts:1-7
  - `buildApp(opts)` registers only `GET /health` → `{status:'ok'}`.
  - The health contract to reproduce is that one route, with no prefix.
- agent-workspace/apps/api/src/server.ts:1-15
  - PORT falls back to 3001 when it is empty or non-numeric. HOST defaults to `127.0.0.1`. The logger is on.
  - `__main__.py` must copy this fallback; plain pydantic int parsing would crash on a non-numeric value.
- agent-workspace/apps/api/test/health.test.ts:1-130
  - Pins: health 200 JSON, real-port reachability, unknown route 404, `/api/health` 404, `POST /health` 404, instance independence, root `workspaces`/aggregate scripts, gitignore checks, and a TS dist build test.
  - This is the full port list. The dist test is dropped and the POST case becomes 405.
- agent-workspace/apps/api/test/ci-workflow.test.ts:1-95
  - Step-order regex `^\s*-?\s*(?:uses|run):`, the first 7 steps, guard last, `.nvmrc` = 24, and guard pass/fail/lookalike fixtures.
  - The Python port can reuse the same regex. The expected step list changes (see Step 9).
- agent-workspace/.github/workflows/ci.yml:1-27
  - A single `verify` job with Node only. The guard is the last `run`.
  - CI edits must keep this order shape.
- agent-workspace/apps/web/src/app.test.tsx:1-40,118-123
  - Line 8 imports `../../api/package.json`. The test asserts `scripts.typecheck` and `scripts.test` are truthy.
  - The shim package.json must keep both scripts.
- agent-workspace/package.json:1-20
  - `workspaces: ["apps/*"]`, `dev:api` = `npm run dev -w @agent-workspace/api`, aggregate scripts use `--workspaces --if-present`.
  - The shim keeps the package name, so root needs no edits.
- agent-workspace/apps/web/src/lib/api.ts:8-15 and agent-workspace/apps/web/vite.config.ts:13-17
  - The web client calls `/health` and needs 2xx + `status==='ok'`. The proxy strips `/api` and targets 3001.
  - Venture routes are mounted without a prefix, so `/api/ventures` from the web resolves correctly.

## Implementation Steps

1. **Scaffold the Python project.** Create `pyproject.toml` (`requires-python = ">=3.12,<3.13"`), `.python-version` (3.12) and the `src/agent_workspace_api` layout. Runtime deps: fastapi, uvicorn[standard], sqlalchemy>=2, psycopg[binary]>=3, alembic, pydantic-settings. Dev deps: pytest, httpx, ruff, mypy. Generate `uv.lock`. Exact version pins: (assumed — confirm at build).
2. **Write the shim `apps/api/package.json`.** Keep `"name": "@agent-workspace/api"` and `private`, and remove every dependency. Scripts: `dev` = `uv run python -m agent_workspace_api --reload`; `lint` = `uv run ruff check . && uv run ruff format --check .`; `typecheck` = `uv run mypy src tests`; `test` = `uv run pytest`; `migrate` = `uv run alembic upgrade head`. Leave out `build`, which root `--if-present` skips. Delete the TS files, tsconfigs and `.oxlintrc.json`, then run `npm install` with Node 24 to regenerate `package-lock.json`.
3. **Settings and DB.** `Settings` (pydantic-settings, `env_file=".env"`) has `database_url: SecretStr`, defaulting to the compose URL `postgresql+psycopg://agent_workspace:agent_workspace@127.0.0.1:5432/agent_workspace` (dev only; see Risks). `db.py` builds the engine with `pool_pre_ping=True` and `hide_parameters=True` from `database_url.get_secret_value()`, plus a `sessionmaker` and a `get_session` dependency that commits on success and rolls back on error. `create_app(settings: Settings | None = None)` owns its engine and disposes it in the lifespan shutdown, so instances stay independent. This mirrors `buildApp` returning a fresh app each call.
4. **ORM models (`models.py`).** Use `MetaData(naming_convention={pk, fk, ix, uq, ck})` with names like `fk_<table>_<col>_<reftable>` and `ix_<table>_<col>`. Every table has a `uuid` PK (Python `uuid4` default), plus `created_at` and `updated_at` as `timestamptz`, with `server_default=now()` and `onupdate=now()`.
   - `ventures`: `name varchar(200) not null`, `description text null`.
   - `stages`: `venture_id` FK → ventures `ON DELETE CASCADE`, `kind varchar(32)`, `status varchar(32)`, `uq_stages_venture_id_kind`, `CHECK kind IN (research, prd, architecture, sdlc_run, staging, change_request)`, `CHECK status IN (pending, in_progress, awaiting_approval, approved, rejected, failed, cancelled)`.
   - `artifacts`: `stage_id` FK cascade, `kind varchar(50)`, `title varchar(200)`, `uri varchar(2000) null`, `content text null`.
   - `approvals`: `stage_id` FK cascade, `decision varchar(16) CHECK IN (approved, rejected)`, `decided_by varchar(200)`, `comment text null`.
   - `runs`: `stage_id` FK cascade, `status varchar(16) CHECK IN (queued, running, succeeded, failed, cancelled)`, `started_at`/`finished_at timestamptz null`.
   - Indexes `ix_artifacts_stage_id`, `ix_approvals_stage_id`, `ix_runs_stage_id` back FK cascade and stage-scoped lookups, because Postgres does not auto-index FKs. `ix_ventures_created_at_id` backs the list keyset.
   - Use Python `StrEnum`s for `StageKind`, `StageStatus`, `ApprovalDecision` and `RunStatus`, shared by models and schemas.
5. **Migration.** `migrations/env.py` takes the URL from `Settings` (or `config.attributes["connection"]` when tests pass one in) and sets `target_metadata = models.Base.metadata`. Hand-write `0001_initial_venture_schema.py` to match the models exactly. `downgrade()` drops the tables in reverse FK order.
6. **Schemas (`schemas.py`).** Every request model sets `model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)`.
   - `VentureCreate`: `name` 1–200, `description` ≤ 5000 or null.
   - `VentureUpdate`: both fields optional, and at least one must be present, else `422 venture.empty_update`. An explicit `name: null` is rejected. `description: null` clears the field.
   - `StageStatusUpdate`: `status: StageStatus`.
   - `VentureOut` embeds `stages: list[StageOut]` in pipeline order. `VentureList` is `{items, next_cursor}`.
7. **Routes (`routes/ventures.py`)**, mounted at the root with no `/api` prefix:
   - `POST /ventures` → 201 + `Location: /ventures/{id}`. Creates the venture and all six stages (`pending`) in one transaction.
   - `GET /ventures?limit=50&cursor=` → 200. Keyset on `(created_at, id)` ascending. `limit` is 1–200. The cursor is opaque base64url `"<iso>|<uuid>"`; a bad cursor → `422 pagination.invalid_cursor`.
   - `GET /ventures/{venture_id}` → 200 or `404 venture.not_found`.
   - `PATCH /ventures/{venture_id}` → 200 with partial update.
   - `GET /ventures/{venture_id}/stages` → 200 list in pipeline order.
   - `GET /ventures/{venture_id}/stages/{kind}` → 200 or 404.
   - `PATCH /ventures/{venture_id}/stages/{kind}` with `{status}` → 200. `approved`/`rejected` → `422 stage.gate_decision_not_allowed`, with a message pointing at the approval flow. There are no transition rules (ELA-17). Setting the same status again is an idempotent 200.
8. **Errors (`errors.py`).** The envelope is `{"error": {"code", "message", "details"}}`.
   - The `RequestValidationError` handler returns 422 `request.invalid` with `details.fields = [{loc, type, message}]` built from `exc.errors()`. It drops `input`, `url` and `ctx` objects, and never uses `str(exc)`.
   - The `StarletteHTTPException` handler maps 404/405 into the envelope (`route.not_found`, `route.method_not_allowed`).
   - `sqlalchemy.exc.OperationalError`/`InterfaceError` → `503 database.unavailable` with a generic message.
   - Unhandled `Exception` → `500 internal.error`. The log line carries the exception class only, never `str(exc)` from SQLAlchemy (see Risks).
   - `GET /health` stays a plain `{"status":"ok"}` route and is never wrapped.
9. **CI (`ci.yml`).**
   - Add `services.postgres` (`postgres:16`, user/password/db `agent_workspace`/`agent_workspace`/`agent_workspace_test`, `ports: ['5432:5432']`, `pg_isready` health options).
   - Add job env `TEST_DATABASE_URL`.
   - Steps: checkout, setup-node, `astral-sh/setup-uv@v6` (version assumed — confirm at build; `enable-cache: true`), `npm ci`, `uv sync --locked --directory apps/api`, lint, typecheck, build, test. The guard step stays last and unchanged.
10. **Local infra and hygiene.** Add `compose.yaml` with a `postgres` service on 5432 and a named volume. Its init creates both `agent_workspace` and `agent_workspace_test` (assumed via `POSTGRES_DB` plus an init SQL snippet — confirm at build). Add `apps/api/.env.example`. Add the Python entries to `.gitignore`. Note that the existing `!.env.example` already un-ignores nested files.
11. **README.** Prerequisites gain uv, Docker and Python 3.12 (installed by uv). Local development becomes `docker compose up -d postgres` → `npm run migrate -w @agent-workspace/api` → `npm run dev:api`. Also update the Scripts table, API routes plus `DATABASE_URL`/`PORT`/`HOST`, the CI steps, and the project structure tree.

## Test Plan

| Test | Expected |
|------|----------|
| `test_health.py::test_health_returns_200_with_status_ok_json` | 200, `application/json`, body `{"status":"ok"}` |
| `test_health.py::test_health_reachable_over_real_http_on_port_zero` | uvicorn subprocess on a free port answers `/health` 200 |
| `test_health.py::test_unknown_route_returns_404` / `test_health_route_is_not_prefixed_with_api` | `/nope` and `/api/health` → 404 envelope `route.not_found` |
| `test_health.py::test_health_rejects_non_get_methods` | `POST /health` → 405 (changed from 404; decided in discovery) |
| `test_health.py::test_create_app_returns_independent_instances` | two `create_app()` calls give distinct apps and engines, both serve `/health` |
| `test_health.py::test_port_fallback` | `resolve_port("")`, `resolve_port("abc")` → 3001; `resolve_port("4000")` → 4000; HOST default `127.0.0.1` |
| `test_ventures_api.py::test_create_venture_returns_201_with_six_pending_stages` | 201, `Location` header, UUID id, stages in pipeline order, all `pending` |
| `test_ventures_api.py::test_list_ventures_paginates_with_cursor` | 3 ventures with `limit=2` → 2 items plus `next_cursor`; next page → 1 item, `next_cursor: null`; empty DB → `{items: [], next_cursor: null}` |
| `test_ventures_api.py::test_get_venture_and_404` | known id → 200; random UUID → 404 `venture.not_found` |
| `test_ventures_api.py::test_patch_venture_partial_update` | name changes, description untouched, `updated_at` advances; `description: null` clears it |
| `test_ventures_api.py::test_stage_list_get_and_patch_status` | PATCH `in_progress` → 200 and persisted; repeat → 200 |
| `test_ventures_api.py::test_stage_patch_refuses_gate_decisions` | `approved`/`rejected` → 422 `stage.gate_decision_not_allowed`, status unchanged |
| `test_persistence.py::test_all_entities_round_trip` | Venture → Stage → Artifact, Approval, Run insert and reload with unique UUIDs and FKs |
| `test_persistence.py::test_stage_kind_unique_per_venture_and_check_constraints` | duplicate `(venture_id, kind)` and out-of-set status raise `IntegrityError` |
| `test_persistence.py::test_cascade_delete_from_venture` | deleting a venture row removes its stages, artifacts, approvals and runs |
| `test_persistence.py::test_data_survives_api_process_restart` | POST through uvicorn subprocess A, terminate it, start B, GET returns the same venture (AC3) |
| `test_migrations.py::test_upgrade_head_creates_schema` | empty DB → `upgrade head` → five tables plus named constraints present |
| `test_migrations.py::test_downgrade_then_upgrade_round_trip` | `downgrade base` leaves no venture tables; `upgrade head` succeeds again |
| `test_migrations.py::test_models_match_migrations` | `alembic.autogenerate.compare_metadata` returns no diffs |
| `test_validation_errors.py::test_field_errors_are_actionable_and_do_not_echo_input` | 300-char name containing `s3cr3t-token` → 422 with `loc ["body","name"]`; response text lacks the token |
| `test_validation_errors.py::test_malformed_json_and_unknown_fields` | bad JSON or an extra field → 422 envelope with no raw body echoed |
| `test_validation_errors.py::test_invalid_cursor_limit_uuid_and_kind` | `limit=0`, `limit=201`, a tampered cursor, a non-UUID id and an unknown kind → 422 naming the field |
| `test_validation_errors.py::test_db_unavailable_does_not_leak_url` | app with `DATABASE_URL` → closed port, password `hunter2` → `GET /ventures` 503 `database.unavailable`; response and caplog lack `hunter2` and the URL |
| `test_repo_wiring.py::test_ci_steps_order_and_guard_last` | the first 9 steps match the new list; the last step is the guard |
| `test_repo_wiring.py::test_ci_guard_pass_fail_lookalikes` | ported fixtures: clean repo → 0, `dev-sdlc/` etc. → 1, lookalikes → 0 |
| `test_repo_wiring.py::test_root_workspace_and_api_shim_scripts` | root `workspaces == ["apps/*"]`, aggregate scripts unchanged, shim has `dev`/`lint`/`typecheck`/`test` |
| `test_repo_wiring.py::test_gitignore_entries` | `.sdlc-runtime/`, `coverage/`, `.venv/` and `__pycache__/` ignored; `.env.example` not ignored |
| `apps/web` vitest (unchanged) | `test_web_and_api_packages_expose_typecheck_and_test_scripts` passes against the shim |
| Full `npm ci && npm run lint && npm run typecheck && npm run build && npm test` | green locally (with compose Postgres) and in CI |

## Risks / Open Questions

| Risk | Mitigation |
|------|------------|
| AC2 decision: the endpoint surface (stage updates allowed, no delete, no Artifact/Approval/Run routes) rests on an unconfirmed `--auto` assumption. | **Decision:** smallest surface that meets AC2, while AC1/AC3 for the other three entities are proven by persistence tests. **Open question:** does product want read endpoints for artifacts and runs in this ticket? |
| AC2/ELA-17 boundary: a status PATCH could be used to bypass a human gate. | **Decision:** reject `approved`/`rejected` with 422, and add no transition rules. ELA-17 owns the state machine. Rejected alternative: native PG enums, because adding values later needs non-transactional `ALTER TYPE`. |
| Stage kinds and status values are assumed (`--auto`). ELA-17 may rename them. | Values sit in the `CHECK` constraints and `StrEnum`s, so changing them is one migration. **Validation step:** confirm the lists with product before merge. |
| AC3 decision: "survives restart" could be shown in-process (a new app instance) or with a real process. | **Decision:** real uvicorn subprocess restart against Postgres. This is stronger proof, at the cost of some test time. In-process engine disposal is not enough on its own. |
| AC4: SQLAlchemy `DBAPIError.__str__` embeds SQL and parameters, and connection errors may embed the host. | `hide_parameters=True`, `SecretStr` settings, handlers that never `str(exc)` into responses, and an unhandled-error log that records the class name only. Covered by `test_db_unavailable_does_not_leak_url`, which asserts on caplog. |
| AC4: pydantic `msg` text for some types (e.g. `literal_error`) lists the allowed values, which is fine. A future custom validator could interpolate input. | The handler builds `details.fields` from `loc`/`type`/`msg` only, and the tests assert that a sentinel value never appears. **Validation step:** reviewers check any new validator messages. |
| A default `DATABASE_URL` with dev credentials in `Settings` could be mistaken for a real secret. | It holds compose-local credentials only, documented as dev-only. Production config is out of scope. **Open question:** should the setting be required, with no default? |
| Degenerate inputs: whitespace-only name, an empty PATCH body, `limit` out of range, ties in `created_at`, a tampered cursor, an empty table. | Strip then `min_length=1`; empty PATCH → 422; `limit` 1–200; keyset tie-break on `id`; cursor decode inside try → 422; empty list → `next_cursor: null`. Each has a test. |
| Consumer ordering: the web `fetchHealth` needs 2xx + `status==='ok'`, and the proxy strips `/api`. | Health has no DB dependency and keeps the exact body. Routes are mounted without a prefix. The vite config and `api.ts` are verify-only. |
| Removing the Node API tests drops CI-guard and root-workspace coverage. | Ported to `test_repo_wiring.py` (pytest runs through `npm test` → shim). The guard step stays last, per `ci-workflow.test.ts#test_ci_workflow_runs_lint_typecheck_build_test_in_order`. |
| `package-lock.json` regeneration on a different npm version could churn unrelated entries or break `npm ci`. | Regenerate with Node 24 (`.nvmrc`) through `npm install` only. CI's `npm ci` is the gate. |
| `astral-sh/setup-uv` version, the compose init for the second test DB, and the dependency version pins are unverified. | Tagged (assumed — confirm at build). **Validation step:** the first CI run on the PR. |
| Tests need a reachable Postgres. Without one, local `npm test` fails. | conftest fails fast with an actionable message (run `docker compose up -d postgres`), and the message does not print the URL. CI provides the service. |
| No auth or CORS on mutating endpoints. | Binds to 127.0.0.1 by default, and the web app uses the same-origin proxy. Auth is listed in Out of Scope. **Open question:** which ticket owns auth? |
| Sync vs async SQLAlchemy. | **Decision:** sync engine with FastAPI threadpool endpoints. This is simpler, has no latency AC, and makes Alembic and pytest easier. Rejected alternative: async (asyncpg), which adds complexity for no current requirement. |

## Rollback / Config notes

- **setting** `DATABASE_URL` — SQLAlchemy URL the API connects to, defaulting to the local compose database; envs: dev; rollback: unset to fall back to the default.
- **setting** `TEST_DATABASE_URL` — Postgres URL pytest migrates and truncates, set as CI job env and in the local `.env`; envs: dev, ci; rollback: remove from the CI env.
- **setting** `PORT` / `HOST` — unchanged semantics (fallback 3001, default 127.0.0.1); envs: dev; rollback: none needed.
- **migration_data** `0001_initial_venture_schema` — creates the five tables, constraints and indexes, with no seed rows; envs: dev, ci; rollback: `uv run alembic downgrade base`.
- Schema: new tables `ventures`, `stages`, `artifacts`, `approvals`, `runs`. No production database exists yet.
- Rollback of the feature: revert the PR. That restores Fastify and the old lockfile. Local Postgres volumes can be dropped with `docker compose down -v`.

## Out of Scope

- Stage state machine, gate enforcement, approve/reject/cancel endpoints, durable jobs, retry/resume, idempotency keys and audit events (ELA-17).
- HTTP endpoints for artifacts, approvals and runs, and delete endpoints for any entity.
- Authentication, authorization and CORS.
- Live run status (SSE or polling) and the process split.
- Web UI for ventures. `apps/web` changes beyond verifying the existing contract.
- Production deployment, Dockerfile for the API, and hosted Postgres.
- Multi-tenant billing, generic agent framework and autonomous production releases (MVP exclusions).