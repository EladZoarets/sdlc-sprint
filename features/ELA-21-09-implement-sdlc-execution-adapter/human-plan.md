---
feature_id: ELA-21
generated_at: 2026-12-12T19:27:58.105254+00:00
source: plan.md
generator: human_plan
schema_version: 1
---

# Human Plan — ELA-21

## What Changes

With a setting turned on, you can start development for a venture whose architecture you approved. The app creates private repositories and runs the existing development pipeline in the background. It ends with open pull requests and linked Linear issues. Nothing is merged.

## Why

This stage is a placeholder today, so an approved design leads nowhere.

## How

```text
┌──────────────┐    ┌─────────┐    ┌────────────────────┐    ┌───────────────┐
│ Approved     │───▶│ Adapter │───▶│ Background coding  │───▶│ Open pull     │
│ architecture │    └────┬────┘    │ session (limited)  │    │ requests      │
└──────────────┘         │         └────────────────────┘    └───────────────┘
                         ▼
                  private repositories, Linear issues, status
```

A stopped run resumes where it left off.

## What Could Go Wrong

- Design text comes from the web and steers an agent on your Mac. Limits reduce this risk but do not remove it, and your GitHub access is what it could reach.
- Each venture gets two private repositories: code and bookkeeping.
- Several details can only be confirmed by a real run, which needs your approval.

## Decisions Required

1. Before the first real run: use your own GitHub access, or a separate limited account?
