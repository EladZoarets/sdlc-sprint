# Validation evidence

Recorded per-task checks. A task with no per-task review was not reviewed per task;
its work is covered by the feature-level review of the complete diff.

## T-01
- Status: done.
- Chaos: skipped.
- Per-task review: not run in /run.
- Test (unit) `npx vitest run` in `/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-16-04-implement-existing-agent-and-venture-b210511f/worktree/features/ELA-16-04-implement-existing-agent-and-venture/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-16-04-implement-existing-agent-and-venture/apps/web`: exit 0, collected 103, passed 103, failed 0, skipped 0.

## T-02
- Status: done.
- Chaos: skipped.
- Per-task review: not run in /run.
- Test (unit) `npm test` in `/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-16-04-implement-existing-agent-and-venture-b210511f/worktree/features/ELA-16-04-implement-existing-agent-and-venture/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-16-04-implement-existing-agent-and-venture/apps/web`: exit 0, collected 129, passed 129, failed 0, skipped 0.

## T-03
- Status: done.
- Chaos: skipped.
- Per-task review: not run in /run.
- Test (unit) `npx vitest run src/routes.test.tsx` in `/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-16-04-implement-existing-agent-and-venture-b210511f/worktree/features/ELA-16-04-implement-existing-agent-and-venture/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-16-04-implement-existing-agent-and-venture/apps/web`: exit 0, collected 82, passed 82, failed 0, skipped 0.

## T-04
- Status: done.
- Chaos: skipped.
- Per-task review: not run in /run.
- Test (unit) `npx vitest run src/readme-design-status.test.ts` in `/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-16-04-implement-existing-agent-and-venture-b210511f/worktree/features/ELA-16-04-implement-existing-agent-and-venture/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-16-04-implement-existing-agent-and-venture/apps/web`: exit 0, collected 2, passed 2, failed 0, skipped 0.
- Test (unit) `npx vitest run src/readme-design-status.test.ts` in `/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-16-04-implement-existing-agent-and-venture-b210511f/worktree/features/ELA-16-04-implement-existing-agent-and-venture/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-16-04-implement-existing-agent-and-venture/apps/web`: exit 0, collected 2, passed 2, failed 0, skipped 0.


## Plan assumptions

The plan tagged these claims `(assumed — confirm at build)`. Treat a `refuted` or `unconfirmed` one as a risk to the feature working on real input.

- A-01 — **refuted**: The real API may return 422 in FastAPI's default `detail` shape rather than the envelope for validation errors — `parseError` falls back to a generic message when `error.message` is absent; validation step: submit a 201-character name directly against the API in dev
  - T-01: refuted — apps/api/src/agent_workspace_api/errors.py registers handle_validation_error for RequestValidationError, returning {"error":{"code":"request.invalid","message":"The request is invalid.","details":{...}}} with status 422; not the FastAPI detail shape.
    - Built instead: parseError still falls back to the generic status message for a detail-shaped body (covered by test_api_fastapi_detail_shape_falls_back_to_generic_message), but real 422s surface the envelope message.
  - T-02: refuted — apps/api/src/agent_workspace_api/errors.py:43 and :85 register handle_validation_error for RequestValidationError, which returns the error envelope.
    - Built instead: The API already returns the {error:{code,message}} envelope for 422s; the UI shows error.message, and parseError's generic fallback stays as a safety net.
  - T-03: not_applicable — Concerns parseError in the venture API client (T-01/T-02); T-03 touches only local-state forms and routes.test.tsx and makes no API call.
  - T-04: not_applicable — T-04 is a README table plus a doc check that reads the README. It makes no API call, so the live API 422 response shape does not affect it (plan.md Risks; task T-04 files list has no API file).
    - Built instead: No API behaviour is relied on or changed.
- A-02 — **confirmed**: The validation rules for agent forms (personality required, at least one permission) are not in the spec — Chosen as minimal meaningful rules . Open question for product
  - T-01: not_applicable — T-01 is the API client and stage title map only; form validation rules belong to the form tasks (T-02/T-03).
  - T-02: not_applicable — Agent-form validation rules belong to T-03; T-02 only touches the venture workspace.
  - T-03: confirmed — spec.md has no validation rules for agent forms (grep for 'personality' returns 0); implemented the plan's minimal rules (personality required after trim, at least one permission), covered by the new settings and new-agent tests.
  - T-04: not_applicable — T-04 covers the README Design status table only. Agent form validation rules (personality, permissions) belong to T-02/T-03, not this task.
    - Built instead: No validation rules are implemented or tested here.
