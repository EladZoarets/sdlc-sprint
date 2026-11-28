---
id: T-03
title: Cut apps/api over from Fastify to FastAPI in npm scripts, CI and docs
owner: ''
status: done
solution: default
depends_on:
- T-02
complexity: L
complexity_rationale: Lockfile regeneration, an unverified uv CI action with a Postgres
  service, and removal of the Node tests must all stay compatible with the root scripts
  and the web test.
files:
- verb: delete
  path: agent-workspace/apps/api/src/app.ts
- verb: delete
  path: agent-workspace/apps/api/src/server.ts
- verb: delete
  path: agent-workspace/apps/api/test/health.test.ts
- verb: delete
  path: agent-workspace/apps/api/test/ci-workflow.test.ts
- verb: delete
  path: agent-workspace/apps/api/tsconfig.json
- verb: delete
  path: agent-workspace/apps/api/tsconfig.build.json
- verb: delete
  path: agent-workspace/apps/api/.oxlintrc.json
- verb: modify
  path: agent-workspace/apps/api/package.json
- verb: modify
  path: agent-workspace/package-lock.json
- verb: modify
  path: agent-workspace/.github/workflows/ci.yml
- verb: modify
  path: agent-workspace/README.md
- verb: create
  path: agent-workspace/apps/api/tests/test_repo_wiring.py
- verb: verify
  path: agent-workspace/.gitignore
- verb: verify
  path: agent-workspace/package.json
- verb: verify
  path: agent-workspace/apps/web/src/app.test.tsx
- verb: verify
  path: agent-workspace/apps/web/src/lib/api.ts
- verb: verify
  path: agent-workspace/apps/web/vite.config.ts
definition_of_done:
- All Fastify sources, tests and TS configs are deleted; the apps/api/package.json
  shim keeps its name, has no dependencies and defines dev, lint, typecheck, test
  and migrate through uv; package-lock.json is regenerated with Node 24
- CI sets up uv, runs a Postgres 16 service with TEST_DATABASE_URL, syncs with --locked,
  and keeps the guard as the unchanged last step; the first CI run on the PR is green
- README describes the new prerequisites, local development flow, scripts, API routes,
  environment variables, CI steps and project structure
- Repo wiring tests pass, including a gitignore check (.sdlc-runtime/, coverage/,
  .venv/, __pycache__/ ignored and .env.example not ignored), covering the assertions
  ported from the deleted Node tests
- npm ci, npm run lint, npm run typecheck, npm run build and npm test pass at the
  root with compose Postgres, including the unchanged apps/web tests
tests:
- test_ci_steps_order_and_guard_last
- test_ci_provides_postgres_for_tests
- test_ci_guard_pass_fail_lookalikes
- test_root_workspace_and_api_shim_scripts
wave: 2
jira_key: ELA-27
chaos_status: skipped
---

## Scope

Replace the Node package with the Python service everywhere the repo wires it: delete the Fastify files, turn `apps/api/package.json` into the uv shim, regenerate the lockfile, update CI and the README, and port the CI and workspace assertions to pytest.

## Approach

1. Write `test_repo_wiring.py` from `ci-workflow.test.ts` (step regex, guard fixtures) and the root workspace and gitignore checks in `health.test.ts` before deleting them. The TS dist build test is dropped.
2. Plan Step 2: shim `package.json` without a `build` script, delete the TS files and configs, run `npm install` with Node 24.
3. Plan Step 9: `ci.yml` with the Postgres service, job env, setup-uv and `uv sync --locked --directory apps/api`; the action version is assumed and confirmed on the first CI run.
4. Plan Step 11: README.
5. Confirm the web contract is unchanged: shim scripts satisfy `app.test.tsx`, and the `/api` proxy and `fetchHealth` need no edit.

## Acceptance Criteria

- AC3: the automated CRUD and migration tests run through `npm test` and in CI against Postgres.
- AC2 (support): the web client and root `dev:api` script reach the new service unchanged.

## Notes

Reverting the PR restores Fastify and the old lockfile; local volumes can be dropped with `docker compose down -v`. The CI `TEST_DATABASE_URL` is the CI half of the setting delivered in T-01.
