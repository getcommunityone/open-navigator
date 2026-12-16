---
pr: 3923
branch: feat/2927-zip-lookup-route
title: "feat(api): GET /api/lookup/zip/{zip} resolves a ZIP from boundary overlap"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 2; read-only pass over the range, each point traced in the code)
verdict: approve-with-nits
---

# PR Review: feat(api): GET /api/lookup/zip/{zip} resolves a ZIP from boundary overlap

## Summary
The PR adds `GET /api/lookup/zip/{zip}` (one slice of #2927). It reads `zip_jurisdiction_overlap` joined to
`jurisdictions` for names and hands the rows to the already-merged `resolve_zip` (95% rule). While the mart isn't
published, the route answers `available: false` with empty lists instead of erroring or inventing places. Rows with no
jurisdiction name are dropped rather than shown under a made-up name, and the ZIP is never logged or traced. Tests
cover each path with a fake pool. Verdict **approve-with-nits**.

## Scope of Change
- Files changed: 4 (+~300 / -2)
- Areas touched: api / web_docs / tests
- Commits:
  - `b73558a2` feat(api): GET /api/lookup/zip/{zip} resolves a ZIP from boundary overlap
- Range reviewed: `f9804fab..b73558a2`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

Merge waits for all four to be green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. Shares come from the mart; the only numbers in code are the owner's 95% and
  the 1% sliver rule already in `api/zip_lookup.py`. Test rows live only in the test file.
- Personal data: clean. The ZIP is used for one query; it isn't stored, logged (warnings log only the exception type)
  or set on a span.
- Destructive or bulky data changes: clean.

## Strengths
- Honest unavailable state (`available: false`) while the mart is missing, matching the meeting-bill routes.
- No invented names: a nameless row is left out.
- "(unincorporated)" label keeps the place question readable without changing the contract's ids.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `api/routes/zip_lookup.py`: the join reads only `jurisdictions`. Special-district rows (FK to `special_districts`
  until #2880) will be dropped as nameless until that join is added; harmless today because no district boundaries are
  loaded (#2928). Add the join with the special-district slice.
- `/api/lookup` isn't in the response-cache prefix list. Fine for now (one indexed lookup); revisit once the mart exists.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/2927-…`, `Refs #2927`; Attributes table copied |
| Conventional Commits | ✅ | co-author trailer present |
| No fabricated data | ✅ | missing mart → `available: false` |
| New Python in `packages/` | n/a | API route |
| dbt for transformations | ✅ | read-only serving query; the 95% logic is presentation of mart rows, as #2927 specifies |
| Naming | ✅ | contract names as in the issue |
| Docs | ✅ | `zip-lookup-by-boundary.md` updated with a dated contract line |
| Telemetry and logging | ✅ | `zip-lookup` span with counts only |
| Tests | ✅ | 11 new tests |

## Test Coverage
`pytest tests/test_api_zip_lookup_route_2927.py tests/test_zip_lookup.py`: 26 passed locally. Covered: partial-city ZIP
(question + resolved county + ZIP+4 trimming), whole ZIP, nameless row dropped, no rows, missing mart, other DB error →
500, four malformed ZIPs → 400 with no query, route mounted in `api.main.app`. Not run: a live query (no mart, no DB).

## Verdict
approve-with-nits. Merge once the four required checks are green.
