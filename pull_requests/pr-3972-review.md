---
pr: 3972
branch: fix/2148-org-type-facet-count
title: "perf(api): count org-type facets without scanning every nonprofit"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (no nested subagent)
verdict: approve-with-nits
---

# PR Review: perf(api): count org-type facets without scanning every nonprofit

## Summary
State organization facet counts joined every row of `mdm_organization_nonprofit`, so `GET /api/search/?types=organizations&facets=org_type&limit=1&state=AL` timed out and the picker omitted the totals. The count now reads `org_type` from `mdm_organization` and looks up `foundation_code` and `ntee_code` by `master_org_id`. On the local warehouse the Alabama call returned in 1.063 seconds, under the 6 second limit, and the plan does not sequentially scan the satellite. Approve with nits.

## Scope of Change
- Files changed: 3 (+65 / -14, excluding generated files)
- Areas touched: api / web_docs
- Commits: `19706ff14` perf(api): count org-type facets without scanning every nonprofit
- Range reviewed: `7b0e360a0..19706ff14`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | not reported yet (one-shot follows this review commit) |
| Documentation Build | not reported yet |
| Backend Tests | not reported yet |
| API Types | not reported yet |
| PR conventions | not reported yet |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The diff has no keys, tokens, or credentialed URLs.
- Fabricated data: clean. The API still returns database counts or omits the facet on timeout. The figures in the PR body (Alabama 49,919 nonprofits, 1,542 foundations, selected 55,277, 1.063s) were read from the local warehouse in this session, not hard-coded into a served path.
- Personal data: clean. Organization type counts only.
- Destructive or bulky data changes: clean. No cache deletion, no warehouse rewrite, no new index.

## Strengths
- The rewrite keeps the existing predicates (`org_type_where`, NTEE `LIKE`) and only changes how `s.foundation_code` and `s.ntee_code` are read, so foundation stays a subset of nonprofit and `selected` does not add it twice. The live Alabama result matched: selected 55,277 equals the sum of the other types.
- `EXPLAIN ANALYZE` of the same shape (cold, 1.695s) is an index scan on `mdm_organization_nonprofit`'s primary key, 55,277 lookups, with no sequential scan of the satellite.
- Tests pin the new shape: no `JOIN mdm_organization_nonprofit`, a `sat.master_org_id = m.master_org_id` lookup, and the NTEE parameter still bound as `E%`. The older facet, timeout, and counts-only tests still pass (35 passed).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `19706ff14` has no `Co-authored-by` trailer. The rubric asks for one when an agent wrote the commit. Non-blocking; the squash message can carry it.
- An organization facet with no state still runs one primary-key lookup per searchable organization, so a national facet can still hit the 6 second timeout and be omitted. That request already timed out on the full join. The done-when line is the Alabama state call, which is the one measured here. Not filed as an issue (#3360: a nit stays in this review).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/2148-org-type-facet-count`. PR says `Closes #2148`. Issue has Problem, Done when, Contract, Read first. |
| Conventional Commits | Yes | `perf(api): count org-type facets without scanning every nonprofit` |
| No fabricated data | Yes | See scans |
| New Python in `packages/` | Yes | No new `scripts/` file. Change is in the existing API route. |
| dbt for transformations | Yes | Serving-query change in the API, not a warehouse transform |
| Naming | Yes | No new columns |
| Keys | Yes | No new public model |
| Calendar years | Yes | Not touched |
| Scope label matches filter | Yes | Same path, parameters, and response fields |
| Match evidence on filtered tiles | Yes | Not a result-list change |
| Docs | Yes | `web_docs/docs/guides/unified-search.md` |
| Telemetry and logging | Yes | Existing span kept |
| Tests | Yes | Shape regression in `tests/test_api_search_org_types.py` |
| Shared libraries | Yes | No `packages/` change |

## Test Coverage
Covered: facet SQL has no satellite join and looks up `foundation_code` by primary key; an NTEE count looks up `ntee_code` the same way; a government count stays on `mdm_organization`; existing timeout and counts-only tests.

Not covered in CI: the live Alabama timing. Run locally: `count_organization_types(state="AL")` in 1.063s, and `pytest` of the three search test modules (35 passed). `ruff` on the whole `search.py` reports pre-existing findings outside this diff; the new helpers were read against those rules and add none of the patterns the file already carries (blind `Exception`, `Optional`). No frontend or dbt model change, so no `tsc` and no `dbt ls`.

## Verdict
approve-with-nits. Nothing blocking. Do not merge until Frontend Build, Documentation Build, Backend Tests, API Types, and PR conventions are green and the PR is mergeable.
