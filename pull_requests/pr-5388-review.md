---
pr: 5388
branch: fix/5386-weekly-decision-count-and-card
title: "fix(web_app): match weekly decision count to listed decisions and hide empty card (#5386)"
author: owner
reviewed_at: 2026-12-25
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: fix(web_app): match weekly decision count to listed decisions and hide empty card (#5386)

## Summary
Clean, minimal fix verified against local Postgres (`atlanta_1304000`, week `2026-12-14`, where `weekly_edition.decision_count=0`, `sections.decisions=[]`, meeting lines summed to `33`, and all 10 topic lines had `summary=null`). The top count now matches the listed decision records (or omits the decision count when the list is empty while edition/meeting totals are non-zero), the empty `"Decisions made"` card is hidden, and topic rows without a summary link directly from the title instead of repeating `"Hear it in the meeting"`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. `noDecisionsText` in `web_app/src/pages/ThisWeek.tsx` is no longer called from `EditionView`, though it remains exported for backwards compatibility with existing unit tests (`ThisWeek.test.tsx`).

## Verification
- `npx vitest run src/pages/ThisWeek.test.tsx` → `1` file / `26` tests passed.
- GitHub Actions checks pending at review commit time.

## Scans
- Secrets: clean.
- Fabricated data: clean (only shows real listed decision count or omits count when list is absent).
- Privacy / nonprofit neutrality: clean.

## Verdict
approve-with-nits.
