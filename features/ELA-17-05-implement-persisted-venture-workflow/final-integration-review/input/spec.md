---
id: ELA-17
title: 05 - Implement Persisted Venture Workflow Engine
status: in_progress
owner: null
created: '2026-12-12'
service_repos:
- agent-workspace
issue_provider: linear
issue_url: https://linear.app/elad-tasks/issue/ELA-17/05-implement-persisted-venture-workflow-engine
parent_jira_id: null
acceptance_criteria:
- '**AC1:** Stage transitions follow configured gates and are persisted.'
- '**AC2:** Runs can be resumed after process restart, and retried without duplicate
  side effects.'
- '**AC3:** API supports approve, reject, cancel and status queries; it prevents unapproved
  stage advancement.'
- '**AC4:** Structured errors and audit events are queryable and tested.'
---

# 05 - Implement Persisted Venture Workflow Engine

## Description

## Implementation

Implement a backend stage-state machine with durable execution jobs, per-stage artifacts, approvals and restart/retry behavior.

## Acceptance Criteria (AC)

* **AC1:** Stage transitions follow configured gates and are persisted.
* **AC2:** Runs can be resumed after process restart, and retried without duplicate side effects.
* **AC3:** API supports approve, reject, cancel and status queries; it prevents unapproved stage advancement.
* **AC4:** Structured errors and audit events are queryable and tested.

## Delivery

Working code and automated tests in the relevant repository, linked to a PR. Do not treat documentation alone as completion.
