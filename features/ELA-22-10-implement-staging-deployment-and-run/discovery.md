---
feature_id: ELA-22-10-implement-staging-deployment-and-run
generated_at: 2026-12-12T00:00:00Z
discovery_version: 1
questions_asked: 0
questions_answered: 0
---

## Synthesis for Architect

Replace the stubbed `staging` stage with a detached, manually triggered deployment to local Docker on the developer's Mac, built from the single open product PR head pinned by SHA in a fresh clone, and add a run monitor panel to the venture workspace showing real data in an English UI. The feature is off by default, with no automatic production deploy or merge. The key constraint is that generated Dockerfiles are untrusted: no Docker socket, repo or host env mounts, no privileged or host network, non-root, dropped capabilities, resource and time limits, and loopback-only binding. Verify early that isolation and a reachable staging URL work together: Docker normally does not publish ports for a container attached only to an internal network, so the plan needs an explicit way to serve the URL without giving the app access to host services (API 3001, Postgres 5432). The SDLC spec must also start requiring a Dockerfile, port and health response, which nothing requires today.

## Codebase Context

Paths are under `apps/` in agent-workspace (explored at f77e1d4); API = `api/src/agent_workspace_api`.

- `API/research.py` (239-247), `API/worker.py` (57) — `staging` currently runs a stub executor
- `API/workflow.py` (29, 189-206) — stage prerequisites; staging is not gated and success approves it
- `API/sdlc.py` (572-608) — commit-before-spawn and step-machine patterns to follow
- `API/sdlc_runtime.py` (118-212) — detached process group, lock, liveness, terminate, env allowlist
- `API/models.py` (227-248) — `sdlc_executions`: PR URLs, Linear issues, base SHAs; no head SHA
- `API/routes/workflow.py` (142-163, 206-238) — cancel hook (SDLC only), execution view, events (oldest-first)
- `web/src/pages/venture-workspace.tsx` (317-376) — monitoring and approvals are fixture state
- `web/src/components/document-stage-panel.tsx` (235-260) — 2s polling, history, errors, retry to reuse
- `api/tests/test_research.py` (559), `api/tests/test_migrations.py` — tests to update
- `web/src/pages/venture-workspace.test.tsx`, `routes.test.tsx`, `README.md` (86-91) — to update

## Confluence Context

## Sprint Context

## Developer Profile Applied

## Prior Art

## Gap Analysis

### Auto-Closed Gaps

- Staging target is local Docker on the developer's Mac → [source: developer]
- Feature is off by default, enabled through settings; deployment starts from a manual button → [source: developer]
- No automatic production deploy or merge (AC5) → [source: developer]
- The whole UI is English → [source: developer]
- What to build: the single open product PR head, SHA pinned; fail if there are several → [source: developer, recommended default]
- A Dockerfile is required from the SDLC spec; otherwise fail with `staging.no_dockerfile` → [source: developer, recommended default]
- Runtime shape: one container, port from `EXPOSE`, `GET /` returns 2xx → [source: developer, recommended default]
- Databases and secrets are not provided; apps needing them are reported as unsupported → [source: developer, recommended default]
- "Tested" (AC1) means the image build steps plus an HTTP smoke test → [source: developer, recommended default]
- `staging_url` and `smoke_test` artifacts are stored, on failure too → [source: developer, recommended default]
- Retry creates a new run and removes the old container; one container per venture until replaced or stopped → [source: developer, recommended default]
- Cost shows the SDLC `total_cost_usd` when available, else "not recorded"; it is not recorded today → [source: developer, recommended default]
- Linked work shows stored Linear keys and PR links; stored PR URLs mix product and sprint PRs → [source: developer, recommended default]
- Monitor is a panel in the venture workspace → [source: developer, recommended default]
- Builds run detached because the worker handles one job at a time; `ExecutorPending` requeues without counting attempts → [source: Explore]
- Retry uses `POST .../stages/staging/runs` → [source: Explore]
- New event types need a migration; lease-exhaustion handling currently covers only the SDLC run, and so does the cancel hook → [source: Explore]
- Logs exist at `<workspace>/logs/<phase>-<n>.jsonl` but no API serves them; cap them and render as text → [source: Explore]
- Never run host git inside the session-writable `repos/<slug>` directory → [source: Explore]

### Questions Asked & Answered
