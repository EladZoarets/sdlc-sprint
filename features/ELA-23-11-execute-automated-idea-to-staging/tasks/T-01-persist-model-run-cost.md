---
id: T-01
title: Persist model run cost and expose it on runs
owner: ''
status: done
solution: default
depends_on: []
complexity: M
complexity_rationale: Touches three model stages plus an additive migration, with
  an unconfirmed provider usage-cost shape.
files:
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/openrouter.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/research.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/prd.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/architecture.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/models.py
- verb: create
  path: agent-workspace/apps/api/migrations/versions/0006_run_cost.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/schemas.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_research.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/worker.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py
- verb: verify
  path: agent-workspace/apps/api/tests/test_prd.py
- verb: verify
  path: agent-workspace/apps/api/tests/test_architecture.py
- verb: verify
  path: agent-workspace/apps/api/tests/test_migrations.py
data_changes:
- kind: migration_data
  target: runs.cost_usd
  environments:
  - dev
  - staging
  - prod
  rollback: alembic downgrade 0005_staging_deployments, then revert the PR
definition_of_done:
- Research, PRD and architecture runs store the provider-reported cost, added atomically
  across attempts, and RunOut returns cost_usd
- A missing, negative, NaN, infinite or boolean cost leaves cost_usd null and the
  run still succeeds
- Migration 0006_run_cost adds a nullable column, older rows read null and downgrade
  drops it
- Tests cover cost recording for all three stages, accumulation, invalid values and
  the migration; existing API tests, lint and typecheck pass
tests:
- test_research_run_cost_recorded_and_exposed
- test_prd_and_architecture_run_costs_recorded
- test_run_cost_accumulates_across_attempts
- test_invalid_or_missing_cost_stays_null
- test_run_cost_migration_upgrades_and_downgrades
wave: 0
chaos_status: skipped
---

## Scope

Capture what OpenRouter charged for each research, PRD and architecture run, persist it in a new nullable `runs.cost_usd` column and return it on `RunOut`. SDLC cost is unchanged and keeps coming from `sdlc.py#total_cost_usd`. No web UI change.

## Approach

1. In `openrouter.py`, send `"usage": {"include": True}` from `post_chat`, parse the optional `usage.cost` and return it with the message in whatever form needs the fewest call-site edits (three callers). Accept only a finite number >= 0 that is not a bool, as `sdlc.py` does. An invalid `usage` value must not fail parsing of the reply.
2. Add `record_run_cost(session_factory, run_id, cost)`: one `UPDATE runs SET cost_usd = COALESCE(cost_usd, 0) + :cost` in its own transaction, a no-op for None.
3. Call it in `research.py` (`execute`), `prd.py#run_prd` and `architecture.py#run_architecture` right after `post_chat` and before output parsing, so a failed parse keeps the spend.
4. Add `Run.cost_usd` as `Numeric(12, 6)`, create `0006_run_cost.py` (down_revision `0005_staging_deployments`) and add `cost_usd: float | None` to `RunOut`.
5. Put the new tests in `test_research.py`, reusing the canned replies from `test_prd.py` and `test_architecture.py`. `test_migrations.py` is read-only in the plan.

## Acceptance Criteria

- AC3: agent cost of each model stage is persisted and readable through a public GET.
- AC2: the cost is persisted evidence the E2E report can read.

## Notes

`worker.py#process_next_job` commits the claim transaction before it calls the executor, so the independent cost update should not block on the run row. The `usage.include` / `usage.cost` shape is assumed by the plan and can only be confirmed by an approved live run.
