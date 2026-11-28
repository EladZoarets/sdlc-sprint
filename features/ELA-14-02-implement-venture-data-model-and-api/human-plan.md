---
feature_id: ELA-14
generated_at: 2026-11-28T14:31:05.716906+00:00
source: plan.md
generator: human_plan
schema_version: 1
---

# Human Plan — ELA-14

## What Changes

- The current small API is replaced by a Python service backed by a PostgreSQL database. The health check keeps working on the same port.
- Users of the API can create, list, view and update ventures, and view and update the status of each venture's pipeline stages.
- Artifacts, approvals and run records are stored in the database but have no public endpoints yet.
- Invalid requests get a clear field-by-field error that never repeats the submitted values or database credentials.

## Why

The later venture pipeline needs saved data that survives restarts. Your architecture document also decided on Python for the backend, and you chose to make that switch here and to use PostgreSQL.

## How

The new service saves everything in the database. Setting up the database is an explicit step, never done automatically at startup. Creating a venture also creates its six stages, all pending. Marking a stage approved or rejected is refused, because human approval gates belong to the next workflow ticket. Tests restart the real service to prove data survives, and run on every pull request.

```text
┌──────────┐     ┌───────────────┐     ┌──────────────┐
│ Browser  │────▶│ Web front end │────▶│ API service  │
└──────────┘     └───────────────┘     └──────┬───────┘
                                              │
                 ┌───────────────┐     ┌──────▼───────┐
                 │ Schema setup  │────▶│   Database   │
                 └───────────────┘     └──────────────┘
```

## What Could Go Wrong

- Replacing a whole service in one pull request makes it larger to review, and the shared dependency lock file is rebuilt.
- Local development will now need Docker and a Python tool manager. Tests fail without a running database.
- The project's existing safety checks move into the new test suite and could lose coverage in the move.
- One edge changes: sending the wrong kind of request to the health check now reports "not allowed" instead of "not found".
- The API has no authentication. It only listens on the local machine by default.
- Some tool versions and the local database setup are not yet verified; the first automated run on the pull request will confirm them.

## Decisions Required

1. Assumed: ventures and stages are the only things exposed through the API, with no delete. Should artifacts and runs also be readable now?
2. Assumed stage names are research, product requirements, architecture, development run, staging and change request, with a fixed set of statuses. Are these right for the workflow ticket?
3. The local development database credentials are built in as a default. Should the connection setting be required instead?
4. Which future ticket owns authentication?
