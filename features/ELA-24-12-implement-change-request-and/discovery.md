---
feature_id: ELA-24-12-implement-change-request-and
generated_at: '2026-12-13T00:00:00+00:00'
discovery_version: 1
questions_asked: 0
questions_answered: 0
---

## Synthesis for Architect

Build a change-request flow on the existing `change_request` stage that reuses the current drafting, approval, SDLC and staging flows in two runs: an approved change brief, then the delta implementation and redeploy. The key constraint is that the current SDLC path assumes one execution per venture, so the feature ID, clones, base SHAs, PR URLs, log names and Linear marker must all become change-specific. The app never merges, so each change stacks on the previous delivery's open PR head, else `main`. These defaults come from exploration under `--auto`; the developer has not confirmed them individually.

## Codebase Context

API paths are under `apps/api/src/agent_workspace_api/` in `agent-workspace`.

- `research.py:241-264` - `change_request` is the last stage and has a placeholder executor
- `workflow.py:49-53` - `approved` and `cancelled` are terminal
- `models.py:141,204-211,243` - one stage per (venture, kind), one active run per stage, one `sdlc_execution` per venture
- `sdlc.py:671-691,394-400,497-506` - venture-derived repos and feature ID; clone only if missing; plan, run `--no-merge`, review
- `sdlc.py:134,348-354,478,518,763` - log names, merged-PR failure, spec push from an unrefreshed clone, Linear marker, execution lookup
- `staging.py:183-192,314,348-371,510-520` - stop, execution lookup, exactly one open PR required, containers replaced before smoke
- `routes/workflow.py:137,151-172,222-278` - execution lookup, cancel, single-execution view
- `worker.py:653` - stage-kind cleanup
- `web/src/pages/venture-workspace.tsx`, `lib/api.ts`, `run-monitor-panel.tsx` - UI surface
- Tests likely to change: `test_research.py:570`, `test_migrations.py:102-175`, `test_workflow_api.py:407`, `test_run_monitor.py:160`, web workspace and monitor tests

## Confluence Context

None.

## Sprint Context

## Developer Profile Applied

## Prior Art

## Gap Analysis

### Auto-Closed Gaps

All entries are the explore report's recommended defaults, applied under `--auto`.

- Data model: `change_requests` table (text, status, base branch, feature ID, timestamps; one active per venture); `sdlc_executions` keyed by venture plus nullable change request → source: Explore
- Eligibility: `sdlc_run` and staging must be approved; only `change_request` reopens → source: Explore
- Flow: run 1 drafts a change brief from stored PRD, architecture, issues and repos, which a person approves; run 2 does the SDLC delta then redeploys → source: Explore
- Base branch: previous delivery PR head if still open (state that the PR is stacked), else `main`; refuse if the old PR was closed unmerged; use `target_branch` in spec front matter → source: Explore
- Repeat changes: several allowed, one at a time, chained; PR merge stays manual → source: Explore
- Change isolation: new feature ID, freshly synced clones, fresh `base_shas` after spec push, empty `pr_urls`, distinct log names, change-specific Linear marker (`vw-run:<venture>` today) → source: Explore
- Staging reads the change's execution, not the venture's first one → source: Explore
- Regression: repo tests in Docker build plus smoke; change spec keeps existing tests and adds delta tests; a passing build does not prove behaviour is preserved → source: Explore
- Failed redeploy: retry the same execution; a failed redeploy currently takes the old version down → source: Explore
- Metrics: cycle time from request to live, approvals and failures from audit events, cost as run cost plus session costs, unknown reported as unavailable → source: Explore
- Include the new stage kind in worker cleanup, cancel and `staging.stop` → source: Explore

### Questions Asked & Answered

## Assumptions under --auto

- Assumed under --auto: Change base is the previous delivery's open PR branch, else main; the app never merges
- Assumed under --auto: One approval on the change brief; one active change per venture
- Assumed under --auto: Regression evidence is the repo tests in the Docker build plus smoke, reported as such
