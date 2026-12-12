---
id: T-01
title: Add venture API client and stage title map
owner: ''
status: done
solution: default
depends_on: []
complexity: M
complexity_rationale: New typed client functions with error-envelope parsing and several
  failure paths to unit-test against a mocked fetch; pattern is new to lib/api.ts
  but fully specified by the plan.
files:
- verb: modify
  path: agent-workspace/apps/web/src/lib/api.ts
- verb: modify
  path: agent-workspace/apps/web/src/lib/api.test.ts
- verb: modify
  path: agent-workspace/apps/web/src/fixtures/venture.ts
- verb: modify
  path: agent-workspace/apps/web/src/fixtures/fixtures.test.ts
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/schemas.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py
definition_of_done:
- lib/api.ts exports ApiStage, ApiVenture, ApiRequestError, createVenture (POST /ventures,
  201 only, empty description omitted) and getVenture (GET /ventures/{encoded id},
  200 only); fetch rejections propagate unwrapped
- Error parsing reads the {"error":{code,message}} envelope and otherwise falls back
  to 'Request failed with status N' / code 'http.<status>' (non-JSON and FastAPI detail
  shapes)
- 'fixtures/venture.ts exports stageTitles: Record<StageKind, string> matching the
  existing fixture stage titles; the venture constant is unchanged'
- Unit tests in api.test.ts and fixtures.test.ts cover every listed skeleton and pass
- npm run typecheck, npm run lint and npm test pass in apps/web
tests:
- test_create_venture_posts_name_and_description_to_ventures
- test_create_venture_omits_empty_description
- test_create_venture_throws_on_non_201_success_status
- test_get_venture_gets_encoded_id_and_parses_200
- test_get_venture_throws_on_non_200_status
- test_api_envelope_error_maps_to_api_request_error_code_and_message
- test_api_non_json_error_falls_back_to_status_message
- test_api_fastapi_detail_shape_falls_back_to_generic_message
- test_api_fetch_rejection_propagates
- test_stage_titles_covers_every_stage_kind_and_matches_fixture
wave: 0
chaos_status: skipped
---

## Scope

Add the venture API client to `apps/web/src/lib/api.ts` (`createVenture`, `getVenture`, response types, `ApiRequestError` and a private error parser) and export a `stageTitles` map from `apps/web/src/fixtures/venture.ts`, with their unit tests. This is the data layer the Venture page (T-02) builds on. The API itself is not touched.

## Approach

Follows plan.md Implementation Steps 1, 2 and 13.

1. `fixtures/venture.ts`: export `stageTitles: Record<StageKind, string>` with the six titles already used in `venture.stages` (Research … Change request). Do not change the `venture` constant.
2. `lib/api.ts`:
   - Types `ApiStage { id; venture_id; kind: StageKind; status: StageStatus; created_at; updated_at }` and `ApiVenture { id; name; description: string | null; created_at; updated_at; stages: ApiStage[] }`, reusing the fixture unions (API values match one for one per `models.py`).
   - `export class ApiRequestError extends Error { status: number; code: string }`.
   - Private `parseError(res)`: JSON envelope → `error.message`/`error.code`; otherwise `Request failed with status N` / `http.<status>`.
   - `createVenture({ name, description? }, signal?)`: `POST ${apiBaseUrl()}/ventures`, `Content-Type: application/json`, body holds only `name` and `description`, and `description` is omitted when empty (`extra="forbid"`). Throws unless 201.
   - `getVenture(id, signal?)`: `GET ${apiBaseUrl()}/ventures/${encodeURIComponent(id)}`. Throws unless 200.
   - Mirror the `fetchHealth(signal)` signature style; let `fetch` rejections propagate.
3. Tests: extend `api.test.ts` (URL, method, headers, body, 201/200 parse, envelope error, non-JSON 500, FastAPI `detail` 422, non-201 success status, fetch rejection) and `fixtures.test.ts` (`stageTitles` covers every `StageKind` and equals `venture.stages[i].title`).

Validation limits and response shape come from `schemas.py#VentureCreate`/`VentureOut` and `routes/ventures.py` (verify only, already confirmed in plan.md Verified Implementation Evidence).

## Acceptance Criteria

- AC2: The Venture screen can use the existing API for idea entry (`POST /ventures`) and stage status (`GET /ventures/{id}`).
- AC3: API failures surface a meaningful English message (envelope message or status fallback).
- AC5: Client behaviour is covered by unit tests.

## Notes

Technical dependency for T-02, which consumes `createVenture`, `getVenture`, `ApiRequestError` and `stageTitles`. No new dependencies.
