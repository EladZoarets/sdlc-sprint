# Task summary

## T-01 — Add Python project, venture data model and initial migration

- Depends on: none
- Files changed: agent-workspace/apps/api/pyproject.toml, agent-workspace/apps/api/uv.lock, agent-workspace/apps/api/.python-version, agent-workspace/apps/api/.env.example, agent-workspace/apps/api/alembic.ini, agent-workspace/apps/api/migrations/env.py, agent-workspace/apps/api/migrations/script.py.mako, agent-workspace/apps/api/migrations/versions/0001_initial_venture_schema.py, agent-workspace/apps/api/src/agent_workspace_api/__init__.py, agent-workspace/apps/api/src/agent_workspace_api/settings.py, agent-workspace/apps/api/src/agent_workspace_api/models.py, agent-workspace/apps/api/tests/conftest.py, agent-workspace/apps/api/tests/test_persistence.py, agent-workspace/apps/api/tests/test_migrations.py, agent-workspace/compose.yaml, agent-workspace/.gitignore
- Main behavior: Create the Python project alongside the existing Fastify sources and deliver the persistence layer: settings, typed ORM entities, the first Alembic revision, local Postgres, and the test harness. No HTTP code, no `db.py`, and no change to the npm package; T-02 adds the service and T-03 performs the cutover.

## T-02 — Add FastAPI service with health, venture and stage endpoints

- Depends on: T-01
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/__main__.py, agent-workspace/apps/api/src/agent_workspace_api/main.py, agent-workspace/apps/api/src/agent_workspace_api/db.py, agent-workspace/apps/api/src/agent_workspace_api/schemas.py, agent-workspace/apps/api/src/agent_workspace_api/errors.py, agent-workspace/apps/api/src/agent_workspace_api/routes/__init__.py, agent-workspace/apps/api/src/agent_workspace_api/routes/health.py, agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py, agent-workspace/apps/api/tests/test_health.py, agent-workspace/apps/api/tests/test_ventures_api.py, agent-workspace/apps/api/tests/test_validation_errors.py, agent-workspace/apps/api/tests/test_restart.py, agent-workspace/apps/api/src/app.ts, agent-workspace/apps/api/src/server.ts, agent-workspace/apps/api/test/health.test.ts
- Main behavior: Build the FastAPI service on top of the T-01 persistence layer: app factory, entrypoint, database session, schemas, error handling, health and venture/stage routes, with their tests. The Fastify sources and the npm package stay in place until T-03.

## T-03 — Cut apps/api over from Fastify to FastAPI in npm scripts, CI and docs

- Depends on: T-02
- Files changed: agent-workspace/apps/api/src/app.ts, agent-workspace/apps/api/src/server.ts, agent-workspace/apps/api/test/health.test.ts, agent-workspace/apps/api/test/ci-workflow.test.ts, agent-workspace/apps/api/tsconfig.json, agent-workspace/apps/api/tsconfig.build.json, agent-workspace/apps/api/.oxlintrc.json, agent-workspace/apps/api/package.json, agent-workspace/package-lock.json, agent-workspace/.github/workflows/ci.yml, agent-workspace/README.md, agent-workspace/apps/api/tests/test_repo_wiring.py, agent-workspace/.gitignore, agent-workspace/package.json, agent-workspace/apps/web/src/app.test.tsx, agent-workspace/apps/web/src/lib/api.ts, agent-workspace/apps/web/vite.config.ts
- Main behavior: Replace the Node package with the Python service everywhere the repo wires it: delete the Fastify files, turn `apps/api/package.json` into the uv shim, regenerate the lockfile, update CI and the README, and port the CI and workspace assertions to pytest.

