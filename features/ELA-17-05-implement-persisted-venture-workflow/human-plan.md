---
feature_id: ELA-17
generated_at: 2026-12-12T13:42:39.511444+00:00
source: plan.md
generator: human_plan
schema_version: 1
---

# Human Plan — ELA-17

## What Changes

The venture service gets a real workflow. A stage can only move along allowed steps, and cannot start until every stage before it is approved. Research, product requirements and architecture wait for a person to approve them; the other stages approve themselves once their work succeeds. You can start or retry a stage, approve it, reject it or cancel it, and see its attempts, its produced documents, its errors and a full history of what happened. Work that was in progress when the service restarted is picked up again, and repeating a request does not create duplicate work.

## Why

Today any stage can be set to any status in any order, nothing records who did what, and no work actually runs. The ticket asks for enforced approval gates, work that survives restarts, safe retries, and errors and history that can be looked up.

## How

Every change to a stage passes through one set of rules, which also writes the history entry. Starting a stage saves a job in the existing database. A background worker inside the service picks the job up, does the work and records the result. A job abandoned by a crash is picked up again after a waiting period, and a late result for a cancelled job is thrown away. The work itself is a placeholder that produces a sample document; real research and writing agents come in later tickets.

```text
   ┌────────┐  start / approve / reject / cancel   ┌──────────────────┐
   │ Client │ ───────────────────────────────────▶ │  Workflow rules  │
   └────────┘ ◀─────────────────────────────────── │  (one gatekeeper)│
                        status and history          └────────┬─────────┘
                                                             │ save
                                                             ▼
   ┌───────────────────┐        pick up job       ┌──────────────────┐
   │ Background worker │ ◀─────────────────────── │     Database     │
   │ (placeholder work)│ ───────────────────────▶ │ jobs and history │
   └───────────────────┘        save result       └──────────────────┘
```

## What Could Go Wrong

- The existing way of setting a stage's status becomes stricter. Moves that work today will be refused, so anything relying on them breaks.
- The database changes. Undoing them loses the new history and error details.
- If a job runs longer than the waiting period, it can be run a second time. The saved results stay correct, but a future real agent would have to tolerate that.
- A cancelled stage cannot be restarted, so it blocks all later stages of that venture.
- Refused requests return an error but are not kept in the history.
- There is no sign-in, so the name of the approver is whatever the caller sends.

## Decisions Required

1. Should approval gates be research, product requirements and architecture only, fixed in the code?
2. Should a cancelled stage be restartable?
3. Should approving a stage start the next one automatically?
4. Should the old manual status change be limited to cancelling only?
