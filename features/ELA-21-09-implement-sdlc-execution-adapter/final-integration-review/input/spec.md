---
id: ELA-21
title: 09 - Implement SDLC Execution Adapter
status: in_progress
owner: null
created: '2026-12-12'
service_repos:
- agent-workspace
issue_provider: linear
issue_url: https://linear.app/elad-tasks/issue/ELA-21/09-implement-sdlc-execution-adapter
parent_jira_id: null
acceptance_criteria:
- '**AC1:** Adapter creates/links issues and selects the correct GitHub repository
  using supported mechanisms.'
- '**AC2:** It invokes /plan, /generate-tasks, /run and /review through an integration
  mechanism verified against real SDLC capabilities.'
- '**AC3:** Run, issue, artifact and PR identifiers remain correlated and visible.'
- '**AC4:** Failures and permission errors are surfaced; retries do not duplicate
  issues/comments/runs.'
- '**AC5:** No uncontrolled merges or production deployment; integration tests pass.'
- '**AC6:** Linear provider dependency is validated or an explicit temporary alternative
  is recorded.'
---

# 09 - Implement SDLC Execution Adapter

## Description

## Implementation

Implement an adapter from Venture Workspace to the existing multi-agents-sdlc execution mechanism and issue backend. Reuse SDLC, do not fork or rewrite it.

## Acceptance Criteria (AC)

* **AC1:** Adapter creates/links issues and selects the correct GitHub repository using supported mechanisms.
* **AC2:** It invokes /plan, /generate-tasks, /run and /review through an integration mechanism verified against real SDLC capabilities.
* **AC3:** Run, issue, artifact and PR identifiers remain correlated and visible.
* **AC4:** Failures and permission errors are surfaced; retries do not duplicate issues/comments/runs.
* **AC5:** No uncontrolled merges or production deployment; integration tests pass.
* **AC6:** Linear provider dependency is validated or an explicit temporary alternative is recorded.

## Delivery

Working code and automated tests in the relevant repository, linked to a PR. Do not treat documentation alone as completion.
