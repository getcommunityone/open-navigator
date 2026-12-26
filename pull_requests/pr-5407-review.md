---
pr: 5407
branch: feat/5402-best-graded
title: "feat(web_app): best graded page changes and one date badge for meeting lists"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: Gemini (Antigravity independent review) and prior read-only frontend-specialist subagent
head_sha: ffc50b5cf4d93c8140a61b313c825968e726ce25
verdict: approve-with-nits
---

# PR Review: feat(web_app): best graded page changes and one date badge for meeting lists

## Summary
Redoes on current main the changes from the grading loop that helped, and adds one date badge for meeting lists. The
first read found one blocking fault (a failed load shown as "no meetings") and five should-fix items. They are fixed in
55b1d319c. An independent Gemini review through head `ffc50b5cf` verified the key changed code and doc files (including
post-review commits `b010776ab` removing `uppercase` on `DateBadge.tsx` and `stories-option-b.css`, and `ffc50b5cf`
updating Search before/after screenshots). No blocking issues remain; what remains is listed below as non-blocking nits.

## Scope of Change
- 59 files total (34 code, doc, and test files: +2483 / -144, plus 25 screenshot assets under `pull_requests/assets/new-layout/5402/`)
- Areas: web_app, api (past-meetings search fields), web_docs, tests
- Range reviewed: `origin/main...ffc50b5cf4d93c8140a61b313c825968e726ce25`

## CI Status
The required checks must be green on the head commit before merge; see the PR's Checks tab.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean across the reviewed diffs and source files.
- Fabricated data: clean (real API data only; failed/missing loads show explicit error or unavailable states; `SHARE_MIN_RECORDED = 20` and `SHARE_MIN_TOPIC = 3` are enforced with broken lines across gap years).
- Personal data: clean (`list_openpublica_meetings` no longer queries unredacted `m.summary`, and responses pass through `redact_response(payload, OP_TEXT_FIELDS)`).
- Nonprofit & neutrality: clean (neutral wording throughout; `NeutralLineNote` preserved on `DataStories`).
- Destructive data changes: clean.
- Post-first-review commits `b010776ab` (sentence-case badges/labels) and `ffc50b5cf` (updated Search screenshots) verified clean.

## Strengths
- Dates are read as calendar days in UTC and impossible dates draw nothing.
- The chart plots the share of recorded meetings with the 20 recorded and 3 topic floor.
- `b010776ab` removes remaining all-caps styling in `DateBadge.tsx` and `stories-option-b.css`.

## Findings
### 🔴 Blocking (Critical)
None open. Fixed: failed loads shown as "no meetings" or "not enough meetings" on Data stories.

### 🟡 Should fix (Important, non-blocking)
None open. Fixed: past-meetings results labelled with the new search while old ones showed; bare agendas and numbered
districts merged or dropped in Latest meetings; a legend entry for a colour not drawn; search over unredacted summaries;
weekly decision count able to disagree with the meeting lines (the card now shows only when they agree).

### 🔵 Nits / suggestions (Minor)
- `WeekMeetingDecisions.tsx`: the edition should serve its decision rows itself; reading each meeting is a second path.
- `WeekMeetingDecisions.tsx`: the first five follow the API's order, not noteworthiness.
- `storiesChart.ts` `pickDefaultLeadSlug`: the ranking can be off while some facts are still loading.
- `openpublica_meetings.py`: `%` and `_` in the search words are not escaped.
- `UnifiedSearch.tsx`: four `no-explicit-any` lint errors on lines this PR does not change.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, Conventional Commits | yes | #5402, CORE-4.2 |
| No fabricated data | yes | |
| Neutral words | yes | |
| Docs | yes | `web_docs/docs/development/best-graded-pages.md` |
| Tests | partly | share chart drawing has no component test |

## Test Coverage
Run locally: `npx vitest run --changed origin/main` (207 passed), `npx tsc --noEmit`, ESLint on the fixed files,
`pytest tests/test_api_openpublica_meetings.py tests/test_openpublica_lookup_index_5215.py` (22 passed). The new search
SQL was run read-only against the local warehouse.

## Verdict
approve-with-nits
