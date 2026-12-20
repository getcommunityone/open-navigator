---
pr: 4928
branch: fix/4876-place-decisions-topic-name
title: "fix(api): read place decision topic titles from civicsearch_topic.name"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (read-only review of the range; no specialist subagent)
verdict: approve
---

# PR Review: fix(api): read place decision topic titles from civicsearch_topic.name

## Summary
`GET /api/places/{jurisdiction_id}/decisions` returned HTTP 500 because `DECISIONS_SQL` selected `t.title` from `civicsearch_topic`. Live `dev` shows that table has `name`, not `title`; the API log recorded `column t.title does not exist` for Tuscaloosa and Seattle. This PR selects `t.name AS topic_title`, adds a regression assertion, and notes the column on the governed decisions page. The fixed SQL runs on `dev`. Verdict: approve. This file replaces the CI bot auto-review.

## Scope of Change
- Files changed: 3 (+6 / -1), plus this review file
- Areas touched: api / tests / web_docs
- Commits:
  - 0ab987fdb fix(api): read place decision topic titles from civicsearch_topic.name
  - 174b5a3a1 docs(pr-4928): auto-write rubric review [skip review] (CI bot; this file replaces it)
- Range reviewed: `9c1136bee..0ab987fdb`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | skipped (no frontend change) |
| Documentation Build | pass |
| Backend Tests | pending at review time |
| API Types | pass |
| PR conventions | pass |
| Trusted author | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. No invented decision counts or dollar amounts.
- Personal data: clean. Endpoint already served decided agenda items.
- Destructive data changes: clean.

## Strengths
- One-column fix matching the live warehouse schema.
- Regression asserts the SQL text, so `t.title` cannot return unnoticed.
- Empty result for `tuscaloosa_01125` is honest: that id has 0 `meeting_decision_item` rows.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `tuscaloosa_0177256` holds 760 decision rows while the issue URL uses `tuscaloosa_01125`. Out of scope unless a later check shows the Meetings page is supposed to resolve to the longer id.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `fix/4876-place-decisions-topic-name`; PR closes #4876 |
| Conventional Commits | yes | `fix(api): ...` |
| No fabricated data | yes | |
| New Python in `packages/` | n/a | Existing API route |
| dbt for transformations | n/a | |
| Naming | yes | Response still exposes `topic_title` |
| Keys | n/a | |
| Docs | yes | Governed page `place-decided-items.md` updated |
| Telemetry | yes | Existing span unchanged |
| Tests | yes | pytest regression |

## Test Coverage
- `pytest tests/test_api_place_decisions.py`: 5 passed.
- `ruff check api/routes/place_decisions.py tests/test_api_place_decisions.py`: clean.
- Warehouse: fixed `DECISIONS_SQL` succeeds; `tuscaloosa_01125` → 0 rows; `tuscaloosa_0177256` → 50 of 760.
- `cd web_docs && npm run build`: success.
- Shared API on port 8001 was not restarted.

## Verdict
approve. Merge once required CI is green on the latest commit and there is no conflict with `main`.
