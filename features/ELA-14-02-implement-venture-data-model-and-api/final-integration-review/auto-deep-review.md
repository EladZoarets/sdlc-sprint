<!-- review-start -->

# Final integration review — ELA-14

Status: passed

## Findings

### FIR-01 — NUL byte in a venture name or description returns 500 instead of a validation error
ID: FIR-01
Severity: non-blocking
Tasks involved: T-01, T-02
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/schemas.py`, `agent-workspace/apps/api/src/agent_workspace_api/models.py`, `agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py`, `agent-workspace/apps/api/src/agent_workspace_api/errors.py`

Scenario:
A client sends `POST /ventures` with `{"name": "Ac\u0000me"}`, or `PATCH /ventures/{id}` with a `description` that contains `\u0000`. The value is valid JSON and passes the T-02 request schema: 1-200 characters after stripping, no character rules. `create_venture` / `update_venture` call `session.flush()`. psycopg 3 refuses to adapt a Python `str` that contains a NUL byte for a PostgreSQL text/varchar parameter (T-01 stores these fields as `String(200)` and `Text`) and raises `psycopg.DataError`. SQLAlchemy wraps it as `sqlalchemy.exc.DataError`. No handler is registered for that class, because only `ApiError`, `RequestValidationError`, `HTTPException`, `OperationalError` and `InterfaceError` have handlers, so `handle_unhandled_errors` returns 500 `internal.error`.

Expected behavior:
AC4: "Payload validation produces actionable errors". The client should get a 422 `request.invalid` response whose `fields` entry names `name` or `description`.

Actual behavior:
The client gets a generic 500 `internal.error` that does not name the field. The transaction rolls back, so no data is corrupted and nothing leaks.

Evidence:
- `agent-workspace/apps/api/src/agent_workspace_api/schemas.py:1103-1104`: `Name` and `Description` limit only length. They do not reject characters that PostgreSQL text columns cannot store.
- `agent-workspace/apps/api/src/agent_workspace_api/models.py:858-859`: T-01 maps these fields to PostgreSQL `String(200)` and `Text`.
- `agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py:65` and `:108`: `session.flush()` is where the DB adapter error is raised.
- `agent-workspace/apps/api/src/agent_workspace_api/errors.py:722-728`: no handler for `DataError`, so the error falls through to the 500 middleware.
- None of the 422 tests in `apps/api/tests/test_validation_errors.py` sends a NUL byte.

These line numbers are positions in `final-integration-review/input/cumulative.diff`, not in the source files.

Required fix:
Reject `\x00` in the shared `Name` and `Description` annotated types in `schemas.py`, for example with a `pattern` or an `AfterValidator`. That turns the case into the standard 422 `request.invalid` envelope. Add one parametrized case to `test_validation_errors.py` for create and for patch.

### FIR-02 — Cursor pagination can skip a venture whose transaction commits after a later one
ID: FIR-02
Severity: non-blocking
Tasks involved: T-01, T-02
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/models.py`, `agent-workspace/apps/api/migrations/versions/0001_initial_venture_schema.py`, `agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py`

Scenario:
T-01 sets `created_at` from `server_default=func.now()`. PostgreSQL `now()` returns the start time of the transaction, not the time of the commit. T-02 pages `GET /ventures` by the key `(created_at, id)` and filters with `> cursor`.
1. Request A's create transaction starts at t1.
2. Request B's create transaction starts at t2 > t1 and commits first.
3. A client lists ventures. The last item on its page is B, so the client receives a cursor at (t2, B.id).
4. A commits with `created_at = t1`.
5. The client follows the cursor. The filter is `(created_at, id) > (t2, B.id)`, so A is never returned on any later page.

Expected behavior:
AC2 says the API lists ventures, and the README says cursor paging walks every venture oldest first. Each committed venture should appear exactly once to a client that walks the cursor chain.

Actual behavior:
A venture whose transaction started before a sibling's but committed after it can be skipped for good by a client that is paging at the time. The window is short because each request has its own short transaction, but the server runs concurrent threadpool requests, so it is reachable.

Evidence:
- `agent-workspace/apps/api/src/agent_workspace_api/models.py:850`: `created_at` uses `server_default=func.now()`.
- `agent-workspace/apps/api/migrations/versions/0001_initial_venture_schema.py:381-383`: the migration uses the same `sa.func.now()` server default.
- `agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py:79` and `:84`: ordering and the keyset filter use `tuple_(Venture.created_at, Venture.id) > decode_cursor(cursor)`.
- `agent-workspace/apps/api/src/agent_workspace_api/db.py:628`: there is one transaction per request.

These line numbers are positions in `final-integration-review/input/cumulative.diff`, not in the source files.

Required fix:
The smallest option is to document this as an accepted limitation of the MVP listing. A better fix is to page on a key that grows in commit order. Using `clock_timestamp()` as the server default would only narrow the window, because the INSERT can still commit after a later row. A full fix needs a key assigned at commit, or a short overlap re-read on the client side. ELA-17 adds a workflow engine that will consume this list, so record the decision before that work starts.

<!-- review-end -->

Final integration review: status=passed; 0 blocking; 2 non-blocking.
