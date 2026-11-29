---
id: ELA-15
title: 03 - Implement Shared UI Design System and Routing
status: in_progress
owner: null
created: '2026-11-29'
service_repos:
- agent-workspace
issue_provider: linear
issue_url: https://linear.app/elad-tasks/issue/ELA-15/03-implement-shared-ui-design-system-and-routing
parent_jira_id: null
acceptance_criteria:
- '**AC1:** Source screenshots/mockups of existing screens are linked in repo or ticket,
  or missing assets explicitly reported as a blocker to visual fidelity.'
- '**AC2:** Reusable page shell, navigation, typography, components and responsive
  styles reflect those source screens.'
- '**AC3:** Routes exist for Agent Dashboard, Agent Detail/Chat, Tasks/Activity, Agent
  Setup and Venture Workspace as appropriate to approved designs.'
- '**AC4:** All user-visible strings and fixtures are English/LTR; component and route
  tests pass.'
---

# 03 - Implement Shared UI Design System and Routing

## Description

## Implementation

Translate the previously created Agent Workspace screens into reusable React components, layout, styling, routes and fixture data. Existing design assets are the source of truth and must be located/attached before visual work.

## Acceptance Criteria (AC)

* **AC1:** Source screenshots/mockups of existing screens are linked in repo or ticket, or missing assets explicitly reported as a blocker to visual fidelity.
* **AC2:** Reusable page shell, navigation, typography, components and responsive styles reflect those source screens.
* **AC3:** Routes exist for Agent Dashboard, Agent Detail/Chat, Tasks/Activity, Agent Setup and Venture Workspace as appropriate to approved designs.
* **AC4:** All user-visible strings and fixtures are English/LTR; component and route tests pass.

## Delivery

Working code and automated tests in the relevant repository, linked to a PR. Do not treat documentation alone as completion.

## Developer Decisions (2026-11-29)

Answered by the developer before planning. These are binding for this feature.

1. **Design assets are missing.** None were found in the ticket, its comments, the `agent-workspace`
   Git history, or by filename in the local project folders. Do not block structural development on
   this, and do not invent a new visual design. Keep the current styling.
2. **Scope:** routes, shared layout, navigation, reusable components and English fixture data.
3. **Functional reference** (screen specifications):
   - Team HQ: agent dashboard.
   - Agent Workspace: Chat, Tasks, Memory, Settings.
   - Create Agent: role, personality, permissions, avatar.
   - Venture Workspace: idea intake, workflow stages, artifacts, approvals, execution monitoring.
4. **Visual fidelity is pending** and must be explicitly marked so. The UI must stay easy to restyle
   once the original designs are provided. This is the AC1 "missing assets reported as a blocker to
   visual fidelity" outcome.
5. **Delivery:** working code, component tests, navigation tests and a PR.
