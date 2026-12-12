---
id: ELA-22
title: 10 - Implement Staging Deployment and Run Monitor
status: in_progress
owner: null
created: '2026-12-12'
service_repos:
- agent-workspace
issue_provider: linear
issue_url: https://linear.app/elad-tasks/issue/ELA-22/10-implement-staging-deployment-and-run
parent_jira_id: null
acceptance_criteria:
- '**AC1:** Generated application can be built, tested and deployed to an isolated
  staging environment.'
- '**AC2:** Staging URL and smoke-test results are stored as venture artifacts.'
- '**AC3:** Run monitor displays real progress, logs, linked issues/PRs, costs and
  errors.'
- '**AC4:** Failed deployments can be retried safely and are visible in English UI.'
- '**AC5:** No automatic production deployment or code merge without authorization.'
---

# 10 - Implement Staging Deployment and Run Monitor

## Description

## Implementation

Build staging delivery from the SDLC execution result plus execution monitoring in the workspace.

## Acceptance Criteria (AC)

* **AC1:** Generated application can be built, tested and deployed to an isolated staging environment.
* **AC2:** Staging URL and smoke-test results are stored as venture artifacts.
* **AC3:** Run monitor displays real progress, logs, linked issues/PRs, costs and errors.
* **AC4:** Failed deployments can be retried safely and are visible in English UI.
* **AC5:** No automatic production deployment or code merge without authorization.

## Delivery

Working code and automated tests in the relevant repository, linked to a PR. Do not treat documentation alone as completion.
