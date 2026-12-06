---
pr: 2106
branch: feat/2101-most-contested-default
title: "feat(topics): maps open on the most contested question for the scope viewed"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: subagent (general-purpose, read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(topics): maps open on the most contested question for the scope viewed

## Summary
Topic pages now open on the question that is most contested in the page's scope, instead of p1. The score is
`least(for, against) / (for + against)` on the public axis, over publishable rows with at least 5 positioned meetings.
The first version let each endpoint pick for its own scope. On a state page that mixed three questions: a national state
map, a per-state county map and a per-town caption. The reviewer found this, and it is fixed: the page asks
`/default-proposition` once and sends that slug to every request. The other two Important findings (unpublishable picks,
an unbounded cache) are also fixed with tests. Remaining items are minor and are listed below. Approve with nits.

## Scope of Change
- Files changed: 12 (+499 / -40, excluding this review)
- Areas touched: api / web_app / web_docs / tests
- Commits:
  - 33175a4f feat(topics): maps open on the most contested question for the scope viewed (#2101)
  - 2686dc05 fix(topics): positions endpoint uses the same scoped most-contested pick as the map (#2101)
  - 8eaaa4d9 fix(topics): one question per page, publishable-only picks, bounded cache (#2101)
  - 74d2709f fix(topics): position breakdown reads the page's question (#2101)
  - (plus the CI bot's review commits and one merge of them)
- Range reviewed: `1ab46c6f..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| PR conventions | pass |
| Backend Tests | pending at writing |
| API Types | pending at writing |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (grep of added lines; pre-commit secret hooks passed).
- Fabricated data: clean. Test counts are labelled stand-ins inside tests; served paths read only the summary views.
- Personal data / privacy: clean. Aggregate meeting counts only.
- Destructive data changes: none. No dbt, no writes.

## Strengths
- One helper (`resolve_proposition`) owns the rule, so the score, floor and fallback live in one place with direct unit tests.
- An explicit `?proposition=` always wins, and only a reader's chosen question travels in links.
- The doc section records the rule, the scopes and the reason for the one-call-per-page design.

## Findings
### 🔴 Blocking (Critical)
None remaining.

### 🟡 Should fix (Important, non-blocking)
Fixed in this PR (verified):
- **The page mixed the nation's, the state's and the town's picks** (`useTopicReading.tsx`; `TopicStory.tsx` caption,
  meetings and county map). Traced: the state-map and divergence calls carried no state, while `/places` and caption facts
  did. Fix: `GET /api/topics/{id}/default-proposition?state=&city=`, read once in the hook. The slug goes to every
  request, including `PositionBreakdown`.
- **The pick ignored the publish gate** (`topic_readings.py` scope SQL). Verified that 6 of 112 state picks were
  unpublishable. Fix: `AND publishable`, with a test.
- **The cache was unbounded on `?city=`.** Fix: capped at 512 entries, with a test.

### 🔵 Nits / suggestions (Minor)
- An unreadable summary used to read as "nothing contested". It is now `default_reason: unavailable`, with a test (fixed).
- The `county_geoid` branch is unused: no endpoint takes a county, so a county view uses its state's pick. Documented in the
  helper. Wire it when a county page exists.
- `_PLACE_SCOPE_SQL` sums same-name towns in one state (for example two Springfields). This is the same name match the
  meetings list already uses, so the endpoints agree. Moving to `jurisdiction_id` scope would be a separate change.
- `/positions` takes no city. The page now passes the slug, so it agrees on the question, but its counts stay per state.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `feat/2101-…`, Closes #2101, issue has all four parts |
| Conventional Commits | yes | co-author trailers present |
| No fabricated data | yes | |
| New Python in packages/ | n/a | api/ only |
| dbt for transformations | yes | the API reads summary views and sums per slug; no JSONB or transform logic |
| Naming / keys / years | n/a | no new models |
| Scope label matches filter | yes | one question per page, and "Showing: <question>" names it |
| Match evidence | n/a | |
| Docs | yes | `jev-topic-positions-design.md` dated section |
| Telemetry | yes | spans on the pick and the new route |
| Tests | yes | pick, ties, floor, fallback, scope routing, explicit, cache, cap, publishable, unavailable, endpoint |

## Test Coverage
- Local: `pytest tests/ -k topic`: 308 passed, 26 skipped. `npx tsc --noEmit` is clean. `ruff format` and `ruff check`
  show only debt already on main in the touched files.
- Not covered: a browser check of a state page showing one question across the map, caption and list. The hook change
  is type-checked, and the endpoint is unit-tested.

## Verdict
approve-with-nits. Merge when Backend Tests and API Types are green.
