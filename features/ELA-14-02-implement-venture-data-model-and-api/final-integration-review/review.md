<!-- review-start -->

# Final integration review — ELA-14

Status: passed

## Findings

### FIR-01 — Keyset cursor uses transaction-start `created_at`, so a slow-committing insert can be skipped by pagination
ID: FIR-01
Severity: non-blocking
Tasks involved: T-01, T-02
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/models.py`, `agent-workspace/apps/api/migrations/versions/0001_initial_venture_schema.py`, `agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py`

Scenario:
Request A (`POST /ventures`) opens its per-request transaction. Postgres `now()` is the transaction start time, so venture A gets `created_at = t1`. While A is still inserting its six stages and has not committed, request B (`POST /ventures`) starts at `t2 > t1` and commits first. A client then calls `GET /ventures` and reaches the last page. B is the last row it sees, so it gets a `next_cursor` of `(t2, B.id)`, or it stores B's position to poll for newer ventures. A then commits with `created_at = t1 < t2`. Every later page request filters on `(created_at, id) > (t2, B.id)`, so venture A never appears to that client.

Expected behavior:
A client that pages through the list with cursors, oldest first, eventually sees every committed venture.

Actual behavior:
A venture whose transaction started before a concurrent insert but committed after it falls behind a cursor the client already holds, and that client never sees it. The window is the length of one create transaction, a few milliseconds, so the risk is low.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/models.py:850` — `created_at` uses `server_default=func.now()`, which is the transaction start time (T-01). The migration matches at `0001_initial_venture_schema.py:382`.
`agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py:1035` (diff line) — `tuple_(Venture.created_at, Venture.id) > decode_cursor(cursor)` builds the keyset on that column (T-02). `encode_cursor` at `ventures.py:978` takes the position from the last row of the page.

Required fix:
Option 1: accept and document that the list is eventually consistent for rows created at the same moment. Option 2: use `clock_timestamp()` as the `created_at` default in both the model and the migration, which shrinks the window but does not fully close it. Option 3: key the cursor on a monotonic identity/sequence column assigned at insert. No change is needed before ship.

### FIR-02 — The API and migrations read `.env` relative to the working directory, but the test harness reads it from a fixed path
ID: FIR-02
Severity: non-blocking
Tasks involved: T-01, T-02, T-03
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/settings.py`, `agent-workspace/apps/api/migrations/env.py`, `agent-workspace/apps/api/tests/conftest.py`, `agent-workspace/apps/api/package.json`

Scenario:
A developer follows the README, copies `apps/api/.env.example` to `apps/api/.env`, and points `DATABASE_URL` at a non-default database. They then run the API or the migrations from the repository root without changing directory, for example `uv run --project apps/api alembic -c apps/api/alembic.ini upgrade head` or `uv run --project apps/api python -m agent_workspace_api`. `Settings` looks for `.env` in the working directory (the repository root), does not find it, and falls back to the built-in default of the local compose `agent_workspace` database. Nothing reports the fallback, so the command migrates or serves a different database than the one configured. The test harness does not have this problem because it anchors its settings to the `apps/api/.env` path.

Expected behavior:
All three consumers resolve the same `apps/api/.env`, whatever the working directory: the API (T-02), the Alembic env (T-01) and the tests (T-01).

Actual behavior:
Only the tests anchor the path. The API and Alembic depend on the working directory being `apps/api`. The npm shim scripts (T-03) do run from `apps/api`, so every documented command works today.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/settings.py:6` — `SettingsConfigDict(env_file=".env", ...)` is relative to the working directory.
`agent-workspace/apps/api/migrations/env.py:24` — `Settings().database_url` is used for the migrate command.
`agent-workspace/apps/api/tests/conftest.py:27` — `env_file=API_DIR / ".env"` is an absolute path.

Required fix:
Anchor `Settings.model_config.env_file` to `Path(__file__).resolve().parents[2] / ".env"` (the `apps/api` directory), the same way `conftest.py` does. This is optional hardening; the documented workflows are not affected.

<!-- review-end -->

Final integration review: status=passed; 0 blocking; 2 non-blocking.

## Out-of-bundle reads
None. Every read was inside `final-integration-review/input/`.
