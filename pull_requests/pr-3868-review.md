---
pr: 3868
branch: feat/854-decision-stance-bars
title: "feat(api): public comment per decision by stance, and its diverging bar rows"
author: claude (cloud worker 5)
reviewed_at: 2026-12-15
reviewer: general-purpose subagent (read-only) + cloud worker 5
verdict: approve-with-nits
---

# PR Review: feat(api): public comment per decision by stance, and its diverging bar rows

## Summary
First part of #854 (Refs). Adds `GET /api/decision-stance` over `decision_public_stance`, with a count query that shares the list's filters, net support as the default order, and `available: false` while the mart isn't published. It also adds `decisionStanceBars.ts`, which builds `DivergingBars` rows, the empty state and a legend from the stance palette. The reviewer's two should-fix findings are fixed in this PR. Verdict: approve-with-nits.

## Scope of Change
- Areas touched: api (new route, registered in `main.py` and `app.py`), web_app (util and test), tests, web_docs
- Range reviewed: `origin/main...feat/854-decision-stance-bars`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks |
| API Types | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none served. Every count comes from the mart. An unpublished mart answers `available: false`, never zeros that look real. Test rows stay in tests.
- Personal data: none. The counts are aggregates per decision, with no names.
- Destructive data changes: none.

## Findings
### 🔴 Blocking
None.

### 🟡 Should fix (fixed in this PR)
- The meeting date joined `event_meeting` on `c1_event_id` with `LIMIT 1` and no order. Several analyses can share that id, and it is null until promotion. It now joins on the documented FK, `event_decision.analysis_id` → `event_meeting.event_meeting_id`.
- `BOX_COLORS.question` and `.neutral` are the same colour, so two legend entries shared one swatch. Questions now use `QUESTION_COLOR` (the map's question tint), and a test checks that every legend colour is distinct.
- `UndefinedColumnError` is no longer read as "not published". A column typo now surfaces as a 503.

### Nits
- The page that lists the bars (inside `ChartFrame`, with a takeaway title and this legend) is the next part of #854.

## Verified
- The f-string escape `{{4}}` renders as `{4}` in the regex.
- `event_decision_id` is text on both sides of the join.

## Local checks
- `pytest tests/test_api_decision_stance_854.py`: 5 passed. `vitest src/utils/decisionStanceBars.test.ts`: 7 passed.
- `tsc`, eslint, `ruff`: clean.
