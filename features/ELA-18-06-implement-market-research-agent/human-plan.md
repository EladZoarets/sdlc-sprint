---
feature_id: ELA-18
generated_at: 2026-12-12T15:11:57.365504+00:00
source: plan.md
generator: human_plan
schema_version: 1
---

# Human Plan — ELA-18

## What Changes

Research on a venture becomes real. You start it from the venture page, watch its status, and get a report with competitors, customer guesses, risks and a go or no-go call. Each claim shows its source link or is marked unverified. You approve or reject the report on the same page.

## Why

Today research returns a placeholder, and it can be approved without any evidence.

## How

A background job sends the venture name and description to a web-searching model and saves the answer as a report. Only links the search itself returned count as sources. Each attempt is kept as its own version.

```text
   ┌──────────┐  start / approve   ┌─────────┐   job    ┌────────────────┐
   │ Web page │ ─────────────────▶ │ Service │ ───────▶ │ Research agent │
   └──────────┘ ◀───────────────── └────┬────┘ ◀─────── └───────┬────────┘
                  status, report        │ save                  │ search
                                        ▼                       ▼
                                  ┌──────────┐            ┌────────────┐
                                  │ Database │            │ OpenRouter │
                                  └──────────┘            └────────────┘
```

## What Could Go Wrong

- Every research attempt costs money, and temporary failures are tried up to three times.
- Without an API key research now fails with a clear message.
- A real source link does not prove the claim next to it is correct.
- Approved research cannot be run again.
- The combination of strict report format and web search still needs one real call to confirm.

## Decisions Required

1. Should unverified claims stay in the report?
2. Should approved research be re-runnable?
