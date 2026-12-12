## At a Glance

**What's changing:** The existing Agent Workspace screens start working instead of only showing placeholders. On the Venture screen you can now enter a venture name and idea and submit it to the real API. You also get a stage timeline you can refresh, artifacts and execution entries with proper empty states, and Approve/Reject buttons that work in the browser for now. Chat, agent settings and the create-agent form get working buttons, input validation and clear English feedback, all still on fixture data. The README records a desktop/mobile check for every screen and marks each one "mockup missing", because no mockups were supplied.

**Solutions:** 1 solution → 1 PR

- **solution** `default` — make the existing agent and venture screens interactive and tested; repos: agent-workspace; prs: 1

**Watch out for:**
- `routes.test.tsx` currently checks that the buttons are disabled and checks the placeholder text. Those tests must be rewritten in the same change, or CI goes red.
- Approve/Reject runs only in the browser. The API refuses `approved`/`rejected` on the stage PATCH, so decisions disappear on reload. The UI says so.
- The Venture screen gains a "Venture name" field, because the API requires a name of 1 to 200 characters. This is the only change to the layout.
- No new dependencies: no Playwright, no form library, no data-fetching library, no user-event. Tests use `fireEvent` and a mocked `fetch`.
- The visual check in AC4 is manual and has to be done by a person. The build can add the README table, but a human has to fill in the desktop/mobile results.

## Summary / Decision

Keep every current layout and route, and make each screen functional in place. Venture idea intake calls a new `createVenture` in `apps/web/src/lib/api.ts` (`POST /ventures`, matching `schemas.py#VentureCreate`). A new `getVenture` (`GET /ventures/{id}`) backs a "Refresh status" action for the stage timeline. Both follow the abort-signal and loading/error pattern in `api-status.tsx#ApiStatus` and parse the `{"error":{code,message,details}}` envelope. Approvals are simulated in component state, because `routes/ventures.py#update_stage_status` rejects `GATE_DECISIONS`. Artifacts and the execution log stay on fixtures, with empty states for a newly created venture. Chat, settings and create-agent become controlled forms with local-only behaviour and inline validation. AC4 goes into the README's "Design status" section as a per-screen table. Tests extend `routes.test.tsx` and add `venture-workspace.test.tsx`, using the existing Vitest + jsdom + Testing Library stack. All of this stays inside `apps/web` plus the README. The API is not touched.

## Component / Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant VentureWorkspacePage
    participant ApiClient as "lib/api.ts"
    participant API as "agent_workspace_api /ventures"

    User->>VentureWorkspacePage: Enter name + idea, click Submit idea
    VentureWorkspacePage->>VentureWorkspacePage: validate (name 1-200 trimmed, idea <= 5000)
    VentureWorkspacePage->>ApiClient: createVenture({name, description}, signal)
    ApiClient->>API: POST /api/ventures
    alt 201
        API-->>ApiClient: VentureOut (stages in pipeline order)
        ApiClient-->>VentureWorkspacePage: VentureOut
        VentureWorkspacePage-->>User: timeline from API stages, empty artifacts/approvals, log entry
    else 4xx/5xx or network error
        API-->>ApiClient: {"error":{code,message}}
        ApiClient-->>VentureWorkspacePage: throws ApiRequestError
        VentureWorkspacePage-->>User: role=alert with message, form kept
    end
    User->>VentureWorkspacePage: Refresh status
    VentureWorkspacePage->>ApiClient: getVenture(id, signal)
    ApiClient->>API: GET /api/ventures/{id}
    API-->>VentureWorkspacePage: VentureOut
    User->>VentureWorkspacePage: Approve / Reject (pending approval)
    VentureWorkspacePage->>VentureWorkspacePage: local state only (no PATCH)
```

## Files to Change

| File | Action | Why |
|------|--------|-----|
| `agent-workspace/apps/web/src/lib/api.ts` | modify | Adds the venture client (`createVenture`, `getVenture`), the API response types and error-envelope parsing for AC2 |
| `agent-workspace/apps/web/src/lib/api.test.ts` | modify | Unit-tests the new client's success, error-envelope, non-JSON and network-failure paths |
| `agent-workspace/apps/web/src/fixtures/venture.ts` | modify | Exports a `stageTitles: Record<StageKind, string>` map so API stages (which have no title) render with the fixture labels |
| `agent-workspace/apps/web/src/fixtures/fixtures.test.ts` | modify | Asserts `stageTitles` covers every `StageKind` and matches the fixture stage titles |
| `agent-workspace/apps/web/src/pages/venture-workspace.tsx` | modify | Adds idea submission, refreshing the timeline from the API, local approve/reject, and empty/loading/error states (AC2, AC3) |
| `agent-workspace/apps/web/src/pages/venture-workspace.test.tsx` | create | Interaction tests for venture submit, validation, API errors, refresh and approvals with a mocked `fetch` (AC5) |
| `agent-workspace/apps/web/src/pages/agent-chat.tsx` | modify | Enables the composer, sending messages in local state and empty-message validation (AC3) |
| `agent-workspace/apps/web/src/pages/agent-settings.tsx` | modify | Replaces the read-only `<dl>` with an editable configuration form that has validation and save/reset in local state (AC3) |
| `agent-workspace/apps/web/src/pages/new-agent.tsx` | modify | Turns the form into a controlled form with validation and an enabled "Create agent" that confirms locally (AC3) |
| `agent-workspace/apps/web/src/routes.test.tsx` | modify | Replaces the disabled-state assertions with interaction assertions and keeps the navigation coverage (AC1, AC5) |
| `agent-workspace/README.md` | modify | Adds the per-screen desktop/mobile comparison table flagged "mockup missing" to "Design status" (AC4) |
| `agent-workspace/apps/web/src/App.tsx` | verify | Confirms all screens already have routes; no new routes are needed (AC1) |
| `agent-workspace/apps/web/src/components/layout.tsx` | verify | Confirms the `links` nav (Team HQ, Tasks, Ventures, New agent) and mobile `Sheet` reach every top-level screen (AC1) |
| `agent-workspace/apps/web/src/pages/agent-detail.tsx` | verify | Confirms the tab `Outlet` context `{ agent }` that the chat and settings tabs consume |
| `agent-workspace/apps/web/src/components/api-status.tsx` | verify | The fetch/abort/state pattern that the venture page must mirror |
| `agent-workspace/apps/api/src/agent_workspace_api/schemas.py` | verify | Source of the validation limits (`VentureCreate`) and the response shape (`VentureOut`, `StageOut`) |
| `agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py` | verify | Confirms `POST ""` returns 201, `GET /{venture_id}` exists and gate decisions are refused |

## Verified Implementation Evidence

- agent-workspace/apps/web/src/pages/venture-workspace.tsx:1-92
  - Verified: the `Section` helper (`aria-labelledby` region), the `<Button disabled>Submit idea</Button>`, static fixture lists, and the existing "No pending approvals." empty state.
  - Why it matters: Tech Lead can size the venture task knowing the five section names and region semantics the tests rely on.
- agent-workspace/apps/web/src/lib/api.ts:1-17
  - Verified: only `apiBaseUrl()` (default `/api`, trailing slash stripped) and `fetchHealth(signal)` exist.
  - Why it matters: the new client functions mirror the `fetchHealth` signature style and use `apiBaseUrl()`.
- agent-workspace/apps/web/src/fixtures/venture.ts:1-90
  - Verified: the `StageKind`/`StageStatus` unions, the `Venture` type and the fixture titles (Research … Change request).
  - Why it matters: these are the source for `stageTitles` and the approval/stage status types.
- agent-workspace/apps/api/src/agent_workspace_api/schemas.py:1-80
  - Verified: `VentureCreate` (name 1–200, description ≤5000, optional), `extra="forbid"` + `str_strip_whitespace`, and that `VentureOut.stages` is sorted in pipeline order.
  - Why it matters: client-side validation must match these limits exactly, and the request body must send only `name`/`description`.
- agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py:122-136
  - Verified: `update_stage_status` raises 422 `stage.gate_decision_not_allowed` for `GATE_DECISIONS = {APPROVED, REJECTED}`.
  - Why it matters: this is why approvals must stay local. No PATCH task is needed.
- agent-workspace/apps/api/src/agent_workspace_api/models.py:27-46
  - Verified: the API `StageKind`/`StageStatus` values match the web unions one for one.
  - Why it matters: API stages can be typed with the existing fixture types without mapping.
- agent-workspace/apps/web/src/components/api-status.tsx:1-40
  - Verified: the `AbortController` in `useEffect`, the `signal.aborted` guard before `setState`, and `role="status"`.
  - Why it matters: this is the pattern to copy for the submit/refresh lifecycle.
- agent-workspace/apps/web/src/routes.test.tsx:30-70,187-199,241-245,342-384
  - Verified: the `renderAt` helper and a `fetch` stub that never resolves; tests assert that "Create agent", "Message"/"Send" and "Submit idea" are disabled, plus the helper texts; the venture test asserts no approve/reject buttons; the create-agent submit test asserts that `fetch` was called only for `/api/health`.
  - Why it matters: these are the exact tests that must be rewritten. Stage listitem `textContent` order is also asserted, so no buttons may go inside stage `<li>`.
- agent-workspace/apps/web/src/pages/new-agent.tsx, agent-chat.tsx, agent-settings.tsx, App.tsx (full files)
  - Verified: the current uncontrolled form, the disabled composer, the read-only `<dl>`, and the route table (`/`, `agents/new`, `agents/:id` + 4 tabs, `tasks`, `ventures`, `*`).
  - Why it matters: Tech Lead can size the three form tasks without re-reading them.

## Implementation Steps

1. **Fixtures.** In `fixtures/venture.ts` export `stageTitles: Record<StageKind, string>` with the six titles already used in `venture.stages`. Do not mutate the exported `venture` constant anywhere. Pages must copy it into state, because tests share the module instance.
2. **API client (`lib/api.ts`).**
   - Add the types `ApiStage { id; venture_id; kind: StageKind; status: StageStatus; created_at; updated_at }` and `ApiVenture { id; name; description: string | null; created_at; updated_at; stages: ApiStage[] }`.
   - Add `export class ApiRequestError extends Error { status: number; code: string }`.
   - Add a private `parseError(res)` helper. It reads `body.error.message`/`code` when the body is JSON in the envelope shape, and otherwise falls back to `Request failed with status N` and code `http.<status>`.
   - Add `createVenture(input: { name: string; description?: string }, signal?)` as a `POST ${apiBaseUrl()}/ventures` with a JSON body and `Content-Type: application/json`. Omit `description` when it is empty, because the API uses `extra="forbid"` and the field is optional. It throws `ApiRequestError` unless the status is 201.
   - Add `getVenture(id, signal?)` as a `GET ${apiBaseUrl()}/ventures/${encodeURIComponent(id)}`. It throws unless the status is 200.
   - Leave `fetch` rejections (network failures and aborts) to propagate. The page maps them.
3. **Venture page state.**
   - Keep the page shell and the five `Section`s. The data source is `useState<Venture>(() => structuredClone(venture))` for the fixture, plus `apiVentureId: string | null`.
   - Idea intake becomes a `<form aria-label="Idea intake form">` with a new `Input` labelled "Venture name" and the existing "Your idea" `Textarea`, both controlled.
   - Validate on submit. A trimmed name that is empty shows "Enter a venture name.". A name over 200 characters shows "Venture name must be 200 characters or fewer.". An idea over 5000 characters shows "Idea must be 5,000 characters or fewer.". Show errors inline with `aria-invalid` and `aria-describedby`.
   - While pending, the button reads "Submitting…" and is disabled. Store an `AbortController` in a ref and abort it in a `useEffect` cleanup. Guard each `setState` with `signal.aborted`, as `ApiStatus` does.
4. **Venture page on success.**
   - Replace the shown venture with the API data mapped into the `Venture` shape: stage `title` comes from `stageTitles[kind] ?? kind`, and `artifacts`, `approvals` and `executionLog` start empty except for one local log entry, "Venture "<name>" created.".
   - Update the page header description and clear the form.
   - Announce "Venture created." through a `role="status"` element.
5. **Venture page on failure.** Render `role="alert"` with the `ApiRequestError.message`. A network `TypeError` shows "Could not reach the API. Check that it is running and try again.". Keep the form values.
6. **Timeline and execution status.**
   - When `apiVentureId` is set, show a "Refresh status" button in "Workflow stages". It calls `getVenture`, shows "Refreshing…" while busy, updates `stages` on success and shows an inline alert on error.
   - Keep the button outside the `<ol>`, so the stage `<li>` `textContent` stays as the existing order test expects.
   - Empty states: "No stages yet.", "No artifacts yet." and "No execution events yet.".
7. **Approvals (local only).**
   - Each pending approval row gets "Approve" and "Reject" buttons with an `aria-label` that includes the approval title.
   - On click, set the approval status, set the matching stage's status to `approved`/`rejected`, and append a log entry such as "Approve the architecture proposal: approved.". The row then leaves the pending list, which falls back to the existing "No pending approvals.".
   - Add the helper text "Approval decisions are kept in this browser session until the approval service is connected."
8. **Agent chat.**
   - The composer becomes a `<form aria-label="Send a message">`, and the Input and Send are enabled.
   - An empty or whitespace message shows the inline error "Write a message before sending." and does not append.
   - A valid message is appended to local state as a `user` message, the input is cleared and focus returns to it.
   - Replace "Chat is not connected yet." with "Messages stay in this browser session. The agent is not connected yet." Do not generate agent replies.
9. **Agent settings.**
   - Build a form `aria-label="Agent settings"` seeded from `agent`. It has a Role `<select>` (`roleOptions`), a Personality `Textarea` and Permission checkboxes (`permissionOptions`), with "Save changes" and "Reset" buttons.
   - Validation: personality is required, and at least one permission is required.
   - On save, show `role="status"` "Settings saved for this session.". Reset restores the fixture values.
   - Reset the form when `agent.id` changes by using `key={agent.id}` on the form.
10. **New agent.**
    - Controlled form with the same validation rules as settings. Enable "Create agent".
    - On a valid submit, show `role="status"` "Agent draft created. Saving agents to the server is not available yet." Make no `fetch` call; the existing assertion that only `/api/health` is fetched still holds.
    - Replace the old helper text.
11. **`routes.test.tsx`.**
    - Delete or rewrite `test_create_agent_submit_is_disabled_with_helper_text`, `test_chat_composer_is_disabled_with_not_connected_text` and `test_venture_intake_and_approvals_offer_no_functional_actions` as positive-interaction tests.
    - Keep the `layout`, `navigation` and `English and left-to-right text` blocks. Extend navigation to click through the agent tabs (Chat → Tasks → Memory → Settings) from an agent card on Team HQ.
12. **`venture-workspace.test.tsx`.** Render through `MemoryRouter` + `App` at `/ventures`, using the same `renderAt` approach. Per test, override `fetch` with `vi.fn().mockResolvedValueOnce(new Response(JSON.stringify(...), { status: 201 }))`. `/api/health` is also called by `ApiStatus`, so route mock responses by URL.
13. **`api.test.ts`.** Cover `createVenture`/`getVenture` URL, method and body, the 201/200 parse, envelope error → `ApiRequestError(code, message)`, a non-JSON 500 → fallback message, and an omitted empty description.
14. **README "Design status".**
    - Add a table with the columns Screen | Route | Mockup | Desktop (1280px) | Mobile (375px) | Notes.
    - Rows: Team HQ, Create agent, Agent chat, Agent tasks, Agent memory, Agent settings, Tasks & activity, Venture workspace, Not found.
    - Every Mockup cell reads "Missing — not invented". The Desktop/Mobile cells hold the result of a manual check, or "Pending manual check" if the build cannot do it.
    - Keep the existing paragraphs.
15. Run `npm run typecheck`, `npm run lint` and `npm test` in `apps/web`.

## Test Plan

| Test | Expected |
|------|----------|
| Navigation: each `links` entry clicked from `/` (desktop nav) | The matching h1 renders and `aria-current="page"` is on the clicked link (AC1) |
| Navigation: agent card → Chat/Tasks/Memory/Settings tabs | Each tab panel renders for the selected agent (AC1) |
| Unknown route `/does-not-exist` | The not-found page renders (existing test kept) |
| Venture: submit with an empty/whitespace name | Inline "Enter a venture name.", `aria-invalid`, no `POST` made (AC3) |
| Venture: a 201-character name / a 5001-character idea | The matching length error, no `POST` (AC3) |
| Venture: a valid submit, `fetch` resolves 201 `ApiVenture` | The button shows "Submitting…" while pending, then the stages from the response show in order with titles, "No artifacts yet.", "Venture created." status (AC2) |
| Venture: the API returns 422 envelope `{"error":{"code":"validation_error","message":"…"}}` | `role="alert"` shows the API message and the form values are kept (AC3) |
| Venture: `fetch` rejects (network) | The alert shows "Could not reach the API…" (AC3) |
| Venture: Refresh status after create, `GET` returns an updated stage status | The stage badge updates; while pending the button reads "Refreshing…" and is disabled (AC2) |
| Venture: Approve the architecture approval | The row leaves Approvals, the Architecture stage reads Approved, a log entry is appended, "No pending approvals." shows (AC2) |
| Venture: Reject the architecture approval | The stage reads Rejected and a log entry is appended (AC2) |
| Venture: unmount during a pending submit | No React state-update warning; the request is aborted |
| Venture: the existing five-sections and stage-order tests | Still pass unchanged against the fixture state |
| Chat: send an empty message | "Write a message before sending." and the list is unchanged (AC3) |
| Chat: send "Hello" | The message is appended as "You" and the input is cleared (AC5) |
| Settings: clear personality, Save | Inline error, no success status (AC3) |
| Settings: change role, Save; then Reset | "Settings saved for this session."; Reset restores the fixture values |
| New agent: submit with no personality / no permission | Inline errors and no confirmation (AC3) |
| New agent: a valid submit | The confirmation status shows and `fetch` was called only for `/api/health` |
| `api.test.ts` client cases | Correct URL and method, body without an empty description, `ApiRequestError` code/message from the envelope, a fallback message for non-JSON |
| `fixtures.test.ts`: `stageTitles` | Has a key for every `StageKind` and equals `venture.stages[i].title` |
| English/LTR block | Still passes; all new strings are English |
| AC4 | README table present with every route listed and "Missing" in each Mockup cell (manual review) |

## Risks / Open Questions

| Risk | Mitigation |
|------|------------|
| `routes.test.tsx` asserts exact labels and disabled states; partial updates leave CI red | Update the three named tests in the same task as each page change; run the full `npm test` before each commit |
| The `fetch` stub never resolves, so new fetch-on-mount behaviour would leave tests stuck in loading | Decision: the venture page makes **no fetch on mount**. It starts from the fixture copy and calls the API only on submit/refresh. Interaction tests override `fetch` per test, routing by URL so `/api/health` stays pending |
| Mutating the shared `venture` fixture leaks state between tests and pages | Always `structuredClone(venture)` into state; a test approves and then re-renders and asserts the fixture is unchanged |
| AC2 approvals: the stage PATCH refuses `approved`/`rejected` (`ventures.py#update_stage_status`) | Decision: local-state approve/reject with visible "browser session" helper text. Rejected alternative: calling PATCH, which returns 422. Open question: is there an approval endpoint (`ApprovalDecision` enum exists in `models.py`) planned for a later story? |
| AC2 idea entry: the API needs `name` but the UI has only an idea textarea | Decision: add a "Venture name" input; the idea maps to `description`. Rejected alternative: deriving the name by truncating the idea, which is lossy and surprising. Open question: does product accept the extra field, given there are no mockups? |
| A newly created API venture has no artifacts, approvals or log on the API | Show empty states plus one local "created" log entry. Do not invent artifacts. Validation step: a QA run against a live API shows six pending stages in pipeline order |
| Degenerate inputs: a whitespace-only name, a name exactly 200 characters, an empty idea, double-click submit, a non-JSON error body, an empty `stages` array, an unknown stage kind | Trim before validating (the API also strips); 200 is accepted and 201 rejected; omit an empty description; disable the button while pending; fall back to an HTTP-status message; "No stages yet."; fall back to the `kind` string for the title |
| The real API may return 422 in FastAPI's default `detail` shape rather than the envelope for validation errors (assumed — confirm at build) | `parseError` falls back to a generic message when `error.message` is absent; validation step: submit a 201-character name directly against the API in dev |
| Local edits in settings/chat reset on tab navigation, because the state is page-local | Acceptable for a fixture-backed story; the helper text says "this browser session". Open question: should agent edits persist across tabs (needs shared context, out of scope)? |
| The validation rules for agent forms (personality required, at least one permission) are not in the spec | Chosen as minimal meaningful rules (assumed — confirm at build). Open question for product |
| AC4 visual comparison needs human eyes; the build agent cannot reliably screenshot | The README table ships with "Pending manual check" where unverified; the developer completes the desktop/mobile cells before merging. Missing mockups are flagged and never invented |
| AC1 "all screens in supplied designs": no designs exist | Treat all routed screens in `App.tsx` as the full set; no new screens; flagged in the README |
| The API runs behind the Vite proxy (`/api` rewrite) only in dev | Use `apiBaseUrl()`, which already honours `VITE_API_BASE_URL`; no change |

## Rollback / Config notes

None — no schema, feature flag, setting or seed-row changes. The API is unchanged. Rollback means reverting the single PR. The existing `VITE_API_BASE_URL` / Vite proxy configuration is reused as is.

## Out of Scope

- New visual design, theming or restyling (no mockups exist; this is flagged in the README).
- Persisting agents, settings or chat messages to a backend; agent replies in chat.
- Any API change, including an approval/gate-decision endpoint and agent/task endpoints.
- Listing or switching between multiple ventures (`GET /ventures` pagination UI).
- Playwright or other browser/E2E and screenshot tooling, form libraries, data-fetching libraries, `@testing-library/user-event`.
- Fixing the hardcoded `bg-green-500`/`bg-red-500` colours in `api-status.tsx` (an existing follow-up).