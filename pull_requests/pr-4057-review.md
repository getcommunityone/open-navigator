---
pr: 4057
branch: feat/854-decision-page-no-comment
title: "feat(web_app): say \"No public comment recorded\" on a decision's own page"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: frontend-specialist subagent (read-only) and coordinator (cloud worker 4)
verdict: approve-with-nits
---

# PR Review: feat(web_app): say "No public comment recorded" on a decision's own page

## Summary
Adds `GET /api/decision-stance/{event_decision_id}` (`{available, item}`, `item: null` when the decision has no
`decision_public_stance` row) and a "Public comment" block on `/decisions/:id` that draws one diverging bar inside
`ChartFrame`, or says "No public comment recorded". Unpublished and failed loads have their own messages, so neither
reads as silence. It closes the last open item of #854. Tests cover the route and every state of the block. Verdict:
approve with one nit.

## Scope of Change
- Files changed: 6 (+242 / -2)
- Areas touched: api, web_app, web_docs, tests
- Commits: 75c0aa7 feat(web_app): say "No public comment recorded" on a decision's own page
- Range reviewed: `a598a8200..75c0aa7`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | running at review time |
| Documentation Build | running at review time |
| Backend Tests | running at review time |
| API Types | running at review time |
| PR conventions | runs on this commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Every count comes from the API; test rows sit only in test files.
- Personal data: clean. The route returns per-decision counts only, with no speaker names.
- Destructive data changes: none. No dbt, migration or `data/cache` change.

## Strengths
- The single-decision SQL reuses the list query, so the two routes can't drift on columns or the meeting-date rule.
- Four separate states (comment, no row or zero speakers, unpublished, error), each tested; loading shows nothing
  rather than a zero.
- Title and legend come from the existing `stanceTitle` and `STANCE_BAR_LEGEND`, as the chart rule requires.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `api/routes/decision_stance.py` `build_one_query`: it derives the one-row SQL by string-replacing `WHERE TRUE` and
  `LIMIT $1 OFFSET $2` in the list SQL. It is correct today (traced: `WHERE TRUE` occurs once, and the lateral join
  uses `ON TRUE`), and `test_one_decision_returns_its_counts` asserts the result. A later edit to the list query could
  break it, but that test would catch it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/854-…`, `Closes #854`; the issue has all four parts |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | Scan clean |
| New Python in `packages/` | n/a | API route only |
| dbt for transformations | ✅ | Reads the mart; no SQL logic added beyond the existing join |
| Naming | ✅ | `state_code` and `state` both served |
| Keys | n/a | No model change |
| Calendar years | n/a | |
| Scope label matches filter | ✅ | The title names the decision's place; the link carries `?state=` |
| Match evidence on filtered tiles | n/a | |
| Docs | ✅ | `meeting-sentiment-design.md` updated |
| Telemetry and logging | ✅ | `decision-stance.one` span; `withSpan` on the fetch; loguru |
| Tests | ✅ | 3 pytest + 5 vitest, each would fail before |
| Shared libraries | n/a | No `packages/` change |

## Test Coverage
Local: `pytest tests/test_api_decision_stance_854.py` passed (8); `npx vitest run src/components/DecisionPublicComment.test.tsx
src/pages/DecisionStancePage.test.tsx` passed (14); `npx tsc --noEmit` clean; eslint and `ruff check` clean.

## Verdict
approve-with-nits: merge once the four required checks are green.
