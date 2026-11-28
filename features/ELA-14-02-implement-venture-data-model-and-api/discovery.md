---
feature_id: ELA-14-02-implement-venture-data-model-and-api
generated_at: '2026-11-28T14:24:01.200069+00:00'
discovery_version: 1
questions_asked: 4
questions_answered: 0
---

## Synthesis for Architect

Replace the Fastify `apps/api` with a Python FastAPI service on PostgreSQL, holding the Venture, Stage, Artifact, Approval and Run entities, in one PR that keeps `GET /health` returning `200 {"status":"ok"}` on port 3001 (both binding developer decisions). All state lives in Postgres, and validation errors must be actionable without echoing input values or exposing database URLs, credentials or stack traces. The main risk is the existing wiring: the web test imports `apps/api/package.json`, root npm scripts skip a folder without one, and removing the Node tests drops CI-guard and root-workspace coverage. Keep the state machine, gate enforcement, approve/reject, durable jobs and audit events out of scope (ELA-17). Endpoint scope, stage kinds and statuses, packaging, and auth/CORS were not put to the developer; they rest on the unconfirmed entries in Assumptions under --auto.

## Codebase Context

Paths are relative to the `agent-workspace` repo. No Python, database, venture-domain, auth or CORS code was seen.

- `apps/api/src/app.ts`, `src/server.ts` — Fastify app to replace; mirror the app-factory split and env defaults (`PORT` 3001, `HOST` 127.0.0.1)
- `apps/api/test/health.test.ts` — health, 404, instance-independence and root-workspace assertions to port; pins `POST /health` 404
- `apps/api/test/ci-workflow.test.ts` — pins CI step order and keeps the plugin-path guard last; relocate this coverage
- `apps/web/src/app.test.tsx` — imports `../../api/package.json` and asserts its `typecheck` and `test` scripts
- `package.json`, `package-lock.json` — `apps/*` workspaces and `dev:api`; regenerate the lockfile or `npm ci` fails
- `.github/workflows/ci.yml` — Node-only `verify` job; needs Python setup and a Postgres service
- `.gitignore` — no Python entries
- `README.md` — stack, prerequisites, scripts, API and CI sections to update
- `apps/web/vite.config.ts` — `/api` proxy to port 3001 with prefix stripped; verify unchanged
- `apps/web/src/lib/api.ts` — `fetchHealth` rejects non-2xx or a status other than `ok`

Local tooling: `uv` and Docker are installed (daemon not running); system `python3` is 3.9.6, so pin a Python version.

## Confluence Context

None — no Confluence context was supplied.

## Sprint Context

## Developer Profile Applied

## Prior Art

## Gap Analysis

### Auto-Closed Gaps

- Backend: replace the Fastify `apps/api` with a Python FastAPI service that holds the venture data model and API, shipped in one PR → [source: developer]
- `GET /health` keeps returning `200 {"status":"ok"}` on port 3001 → [source: developer]
- Database is PostgreSQL for local development and CI → [source: developer]
- No venture workflow requirements input was seen in the service repo, so use the Project Context section of spec.md (its architecture proposal is unvalidated except where marked decided) → [source: trivial]
- AC4 error handling: field-level actionable errors from a custom validation handler that does not echo input values; no database URLs, credentials or stack traces in responses or logs; covered by tests → [source: spec.md AC#4]
- AC3 persistence: all state lives in Postgres, never in process memory; automated tests cover CRUD, migrations and survival across an API restart → [source: spec.md AC#3]
- Python libraries: SQLAlchemy 2 with a Postgres driver, Alembic migrations, Pydantic settings, pytest with an HTTP test client, ruff and a type checker → [source: trivial]
- Local database provisioning: add a compose file for Postgres and an `.env.example`, and extend `.gitignore` with Python entries → [source: trivial]
- Idempotency keys: the project rule names jobs, and durable jobs belong to ELA-17, so no idempotency-key mechanism on the create endpoints in this ticket → [source: trivial]
- HTTP behaviour beyond the health contract: keep unknown routes and `/api/health` at 404 and keep the `PORT` and `HOST` env defaults; the framework default 405 for `POST /health` is acceptable and the ported test is updated → [source: Explore]

### Questions Asked & Answered

**Q1:** Which operations should the API expose for each entity? The Implementation section says 'CRUD API', but AC2 names only create, list, retrieve and update for ventures and their stage states.
*Why it matters:* This sets the route, schema and test scope, and keeps approve/reject behaviour (ELA-17) out of this ticket.
**A:** Not answered by the developer (--auto); see Assumptions under --auto.
**Rationale:** Recommended default: smallest surface meeting AC1 and AC2; delete and cascade behaviour can be tested at the persistence level, and no Approval routes can record gates before ELA-17 enforces them.

**Q2:** What stage kinds and status values should exist, and what may a stage-state update change before ELA-17 adds the state machine and gate enforcement?
*Why it matters:* The schema, constraints and update validation depend on these values, and ELA-17 builds on them.
**A:** Not answered by the developer (--auto); see Assumptions under --auto.
**Rationale:** Recommended default: kinds follow the pipeline (idea is the venture itself); refusing approval outcomes prevents bypassing human gates.

**Q3:** After Fastify is replaced by FastAPI, how should apps/api be packaged and wired into the root npm scripts, CI and the existing Node tests?
*Why it matters:* The web test imports `apps/api/package.json`, root scripts skip a folder without one (breaking `dev:api`), and deleting the Node tests removes CI guard and root workspace coverage.
**A:** Not answered by the developer (--auto); see Assumptions under --auto.
**Rationale:** Recommended default: least churn to root commands and the web test contract. Keep the CI guard step last, with its test coverage relocated to a suite that survives removal of the Node API.

**Q4:** Does this ticket need authentication or CORS on the venture API?
*Why it matters:* Neither the spec nor the repository has auth, and adding it would change every route and test.
**A:** Not answered by the developer (--auto); see Assumptions under --auto.
**Rationale:** Recommended default: no acceptance criterion asks for it, the web app uses the Vite proxy, and a loopback-only default limits exposure.

## Assumptions under --auto

- Assumed under --auto: Which operations should the API expose for each entity? The Implementation section says 'CRUD API', but AC2 names only create, list, retrieve and update for ventures and their stage states. Assumed answer: Ventures: create, list, retrieve, update. Stages: list, retrieve, update state. Artifact, Approval, Run: schema, migrations, typed models and persistence tests only. No delete.
- Assumed under --auto: What stage kinds and status values should exist, and what may a stage-state update change before ELA-17 adds the state machine and gate enforcement? Assumed answer: Fixed kinds from the pipeline (research, prd, architecture, sdlc_run, staging, change_request), all created with the venture; small status enum (pending, in_progress, awaiting_approval, approved, rejected, failed, cancelled) with 'approved' and 'rejected' refused by the update endpoint; no transition rules
- Assumed under --auto: After Fastify is replaced by FastAPI, how should apps/api be packaged and wired into the root npm scripts, CI and the existing Node tests? Assumed answer: uv-managed Python project (pyproject.toml, lockfile, pinned Python) plus a shim apps/api/package.json whose dev, lint, typecheck, build and test scripts call uv; port the CI-workflow and root-workspace assertions; add Python setup and a Postgres service to CI
- Assumed under --auto: Does this ticket need authentication or CORS on the venture API? Assumed answer: No auth and no CORS; keep the default bind to 127.0.0.1 and the existing web proxy, and record auth as out of scope
