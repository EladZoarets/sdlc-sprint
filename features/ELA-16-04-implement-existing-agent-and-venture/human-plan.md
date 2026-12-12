---
feature_id: ELA-16
generated_at: 2026-12-12T10:20:21.217025+00:00
source: plan.md
generator: human_plan
schema_version: 1
---

# Human Plan — ELA-16

## What Changes

Every screen that today only displays placeholders becomes usable. On the venture screen, a person can name a venture, describe the idea and submit it to the real service, then see the six workflow stages come back and refresh their status. They can approve or reject pending approvals, and artifacts and activity show friendly empty messages until something exists. The chat screen lets someone write and send messages. The agent settings screen becomes an editable form with save and reset. The create-agent form checks its inputs and confirms what it did. The README gains a table recording a desktop and mobile check for every screen.

## Why

The ticket asks for the existing screens to behave like real product screens: working buttons, input checks, and clear loading, empty and error messages, with tests proving navigation and the main interactions. No design files were supplied, so nothing is redesigned. Each screen is flagged "mockup missing" instead of being invented.

## How

The current layouts and routes stay exactly as they are, and each page is made interactive in place. Idea submission and stage refresh talk to the existing venture service through a small new client that reports loading, failure and server error messages in plain English. Approvals are remembered only in the open browser tab, because the service refuses to record approval decisions today. Chat, settings and create-agent work entirely on sample data. The old tests that expected disabled buttons are rewritten, and new tests cover submitting, validation, errors, refreshing, approving and moving between screens. No new libraries are added.

```text
          ┌──────────┐
          │  Person  │
          └────┬─────┘
               │ fills in, submits, approves
               ▼
   ┌───────────────────────┐   submit / refresh   ┌───────────────────┐
   │    Venture screen     │ ───────────────────▶ │  Venture service  │
   │ form, stages, history │ ◀─────────────────── │   (existing API)  │
   └───────────┬───────────┘   stages or error    └───────────────────┘
               │ approve / reject
               ▼
   ┌───────────────────────┐
   │  In-tab state + sample│   chat, settings and create-agent
   │  data (nothing saved) │   use the same local approach
   └───────────────────────┘
```

## What Could Go Wrong

- Approve and reject decisions disappear when the page is reloaded, because the service cannot store them yet. The screen says so.
- The venture screen gains a required "Venture name" field, a small layout change not in any design, because the service requires a name.
- The rules that agent forms need a personality and at least one permission are assumptions, not from the ticket.
- The existing tests are strict about labels and button states, so any missed update turns CI red.
- The desktop and mobile check can only be completed by a person, so the README cells may say "Pending manual check" until someone fills them in.

## Decisions Required

1. Is the extra "Venture name" field on the venture screen acceptable without a design to confirm it?
2. Should approve and reject remain browser-only for now, or should the service be extended to record approval decisions in a follow-up story?
3. Are "personality required" and "at least one permission" the right checks for the agent forms?
