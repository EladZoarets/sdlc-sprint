---
id: ELA-14
title: 02 - Implement Venture Data Model and API
status: in_progress
owner: null
created: '2026-11-28'
service_repos:
- agent-workspace
issue_provider: linear
issue_url: https://linear.app/elad-tasks/issue/ELA-14/02-implement-venture-data-model-and-api
parent_jira_id: null
acceptance_criteria:
- '**AC1:** Schema and migrations exist for each entity with unique IDs and relationships.'
- '**AC2:** API creates, lists, retrieves and updates ventures and their stage states.'
- '**AC3:** Data survives API restart, with automated CRUD and migration tests.'
- '**AC4:** Payload validation produces actionable errors, without leaking secrets.'
---

# 02 - Implement Venture Data Model and API

## Description

## Implementation

Implement typed Venture, Stage, Artifact, Approval and Run entities plus persistence and CRUD API. Use existing venture workflow requirements as input.

## Acceptance Criteria (AC)

* **AC1:** Schema and migrations exist for each entity with unique IDs and relationships.
* **AC2:** API creates, lists, retrieves and updates ventures and their stage states.
* **AC3:** Data survives API restart, with automated CRUD and migration tests.
* **AC4:** Payload validation produces actionable errors, without leaking secrets.

## Delivery

Working code and automated tests in the relevant repository, linked to a PR. Do not treat documentation alone as completion.

## Developer Decisions (2026-11-28)

Answered by the developer during planning. These are binding for this feature.

1. **Backend:** ELA-14 includes replacing the Fastify `apps/api` with a Python FastAPI service,
   keeping the `GET /health` route (`200 {"status":"ok"}`) and port 3001. The replacement and the
   venture data model and API ship in one PR.
2. **Database:** PostgreSQL, for local development and CI.

## Project Context (from the Linear project and its "Suggested System Architecture" document)

The architecture document is a proposal that has not been validated in a spike, except where it
marks a decision as decided.

- Pipeline: idea -> research (gate 1) -> PRD (gate 2) -> architecture (gate 3) -> SDLC run ->
  staging -> change request. Every gate is a human approval enforced by the API. Production deploys
  and merges are never automatic.
- `apps/api` (port 3001) owns venture CRUD, approvals and status, and the Venture, Stage, Artifact,
  Approval and Run entities.
- ELA-17 (separate ticket, out of scope here) adds the workflow engine: the stage state machine,
  gate enforcement, durable jobs, approve/reject/cancel, retry and resume, audit events.
- Rules from the first ticket: state lives in Postgres and never in process memory; jobs are
  idempotent (idempotency keys); servers hold no per-user memory.
- Open and not decided here: process split, live run status (SSE or polling).
- MVP exclusions: multi-tenant billing, generic agent framework, autonomous production releases.
