---
pr: 3303
branch: fix/3300-coming-up-confirmed-only
title: "fix(api): Coming up counts only meetings whose agenda or notice names the topic (#3300)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (read-only agent)
verdict: approve-with-nits
---

# PR Review: Coming up counts only confirmed meetings (#3300)

## Summary
`/api/topics/{topic}/upcoming` now counts only items whose agenda, official notice or host event page names the topic
(`match_basis <> 'place_discussed_before'`), reports the rest as a separate `watching` figure, and orders confirmed items
first. The panel, home card line, headline and availability check follow. The SQL, ordering and frontend fallbacks trace
correctly, the change makes the headline claim provable (AGENTS.md "Prove every claim"), the governed doc is updated, and
the API and vitest tests pass locally. Only nits remain.

## Scope of Change
- Files changed: 9 (+~150 / -~19, excluding api.types.ts)
- Areas touched: api, web_app, web_docs
- Commits:
  - 25c3e07f8 fix(api): Coming up counts only meetings whose agenda or notice names the topic (#3300)
- Range reviewed: `origin/main...HEAD` (head 25c3e07f8, before the review commit)

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | pending when read (all queued) |
| Detect Docker-relevant changes | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The figures in the doc (630/9, 1,217/20, 64,574/63,394) are dated measurements in docs, not served. Test numbers stay in tests. Empty states say "No posted agenda ... yet" and never invent a count.
- Personal data: clean. Privacy and data ethics: clean. Destructive/bulky data: clean.

## Strengths
- `FILTER` pair partitions rows cleanly; `n` and `watching` are disjoint, and `total` stays the sum of `n` only.
- `ORDER BY (match_basis = 'place_discussed_before')` puts false (confirmed) first; the rest of the old ordering is kept, so the LIMIT keeps confirmed items.
- Frontend: "Next:" and the headline skip `place_discussed_before` items, `d.watching ?? 0` guards older responses, and `upcomingAvailability` and the empty-panel test use `items.length` / `total + watching` so a watching-only scope is not shown as empty.
- The `broader` offer still triggers on `total == 0`, tested for the watching-only case.
- Live-mart test updated to compare both figures.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `api/routes/topic_upcoming.py` (`_COUNTS_SQL`, `_ITEMS_SQL`): `match_basis` is only documented as non-null in the Pydantic model; a NULL row would be in neither `n` nor `watching` and would sort last. Confirm `topic_upcoming` declares `not_null` on `match_basis` (dbt `schema.yml`), or use `IS DISTINCT FROM`. Not verified in the warehouse.
- `web_app/src/api/topicUpcoming.ts`: `watching?` is optional while the generated type has it required; fine for old caches, but could be required once deployed.
- The "Showing the first N of M" note now counts watching items in M; good, but the doc could say so.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `Closes #3300`, branch `fix/3300-...` |
| Conventional Commits | Pass | |
| No fabricated data | Pass | |
| Trends are shares | Pass | No trend claim; plain counts of items |
| Docs with change | Pass | `web_docs/docs/development/topic-upcoming.md` updated |
| Tests | Pass | Two new API tests, one vitest case; regression for the headline |
| Generated types | Pass | `api.types.ts` carries `watching` |

## Test Coverage
Ran locally: `tests/test_api_topic_upcoming.py` 11 passed, 5 skipped (live-warehouse tests skip when the DB is unreachable); `web_app/src/utils/topicUpcoming.test.ts` 5 passed. `tsc` and the CI checks not run locally.

## Verdict
approve-with-nits. Merge once the required CI checks go green.
