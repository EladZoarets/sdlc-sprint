<!-- review-start -->

# Final integration review — ELA-19

Status: passed

## Findings

### FIR-01 — A version conflict on save leaves the stale draft open and says the latest version is shown
ID: FIR-01
Severity: non-blocking
Tasks involved: T-01, T-02
Files involved: `agent-workspace/apps/web/src/components/prd-panel.tsx`, `agent-workspace/apps/api/src/agent_workspace_api/workflow.py`

Scenario:
User A opens Edit on PRD version 1. User B (or a second tab) saves version 2. User A clicks "Save new version". The API returns 409 `artifact.version_conflict`. The panel reloads and sets the message "Only the latest version of the PRD can be edited. The latest version is now shown." The draft is not cleared, so the panel still renders the editor with A's text and `baseId` set to version 1. The document view stays hidden.

Expected behavior:
After a stale-version conflict, the user can see the latest version, as the message says, and has a way to retry against it without silently losing the typed text.

Actual behavior:
Version 2's content is not shown. Only the "Version 2" label and the history change. Every further "Save new version" fails with the same 409. The only way out is Cancel, which discards the draft. The panel test for stale conflicts covers only the approve path, so this path is untested.

Evidence:
`agent-workspace/apps/web/src/components/prd-panel.tsx:366` — `draft ? (editor) : (document view)`, so the latest document is hidden while a draft exists.
`agent-workspace/apps/web/src/components/prd-panel.tsx:311` — `save` clears the draft only in `onSuccess`.
`agent-workspace/apps/web/src/components/prd-panel.tsx:275` — `send` reloads and appends "The latest version is now shown." for every code in `STALE_CODES`, which includes `artifact.version_conflict`.
`agent-workspace/apps/api/src/agent_workspace_api/workflow.py:355` — the edit is refused whenever `baseId` is not the latest version.

Required fix:
On `artifact.version_conflict`, either keep the draft and show the latest version next to it with an explicit action to rebase onto it, or show a message that is true for this path (for example "A newer version exists. Copy your changes, then press Cancel to see it."). Add a panel test for a stale save.

### FIR-02 — A PRD stage already awaiting approval with the old placeholder cannot be decided or regenerated from the UI
ID: FIR-02
Severity: non-blocking
Tasks involved: T-01, T-02
Files involved: `agent-workspace/apps/web/src/components/prd-panel.tsx`, `agent-workspace/apps/api/src/agent_workspace_api/workflow.py`, `agent-workspace/apps/api/src/agent_workspace_api/worker.py`

Scenario:
A venture ran the PRD stage before this change. The placeholder executor stored an artifact of kind `summary` and the stage moved to `awaiting_approval`. After the upgrade, the user opens the venture. The panel filters artifacts to kind `prd`, finds none, and so renders no document, no Edit, no Approve and no Reject. "Generate PRD" is disabled because the stage is `awaiting_approval`.

Expected behavior:
The user can reject the stage (which the API allows with no PRD document) and then generate a real PRD.

Actual behavior:
The panel offers no action. Approval correctly returns 409 `prd.document_missing`, but recovery needs a direct API call to `POST .../stages/prd/reject`. The same applies to any PRD stage moved to `awaiting_approval` by a manual PATCH. This affects only existing or manually patched data.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/worker.py:57` — `stub_executor` returns a `summary` artifact, which was the PRD output before this feature.
`agent-workspace/apps/api/src/agent_workspace_api/workflow.py:307` — reject takes `latest_artifact(..., "prd")`, which may be `None`, so the API permits it.
`agent-workspace/apps/web/src/components/prd-panel.tsx:384` — Approve and Reject sit inside the `document && (...)` branch.
`agent-workspace/apps/web/src/components/prd-panel.tsx:336` — Generate is disabled for the `START_BLOCKED` statuses, including `awaiting_approval`.

Required fix:
Render the Reject action when the stage is `awaiting_approval` even if there is no readable PRD document, sending no `artifact_id`. Add a panel test for that state.

<!-- review-end -->

Final integration review: status=passed; 0 blocking; 2 non-blocking.

## Out-of-bundle reads
- `agent-workspace/apps/api/src/agent_workspace_api/worker.py` — checked which artifact kind the placeholder executor stored for PRD before this change, to assess the upgrade path.
