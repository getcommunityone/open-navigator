---
pr: 4154
branch: fix/4141-search-spelling-every-type
title: "fix(search): correct a misspelled query for every type, not only transcripts"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 3)
verdict: approve
---

# PR Review: fix(search): correct a misspelled query for every type, not only transcripts

## Summary
When a query matches nothing as typed in any requested type, `unified_search` now asks the transcript lexicon for the
nearest real spelling and re-runs itself once under it, returning top-level `corrected_query` / `corrected_from`.
`counts_only` calls take the same path, so the home picker's counts and the search page's results agree on the
spelling. A query with any match as typed is untouched, a failed leg is never retried, and a ContextVar stops a second
correction. The search page names the spelling searched. Mocked API tests and a component test cover every Done-when
line. Verdict: approve.

## Scope of Change
- Files changed: 7 (+243 / -0)
- Areas touched: api / web_app / web_docs / tests
- Commits:
  - 89c3de4fb fix(search): correct a misspelled query for every type, not only transcripts
  - 74b62a976 fix(search): tidy the spelling-retry helpers (lint)
- Range reviewed: `b620ff960..74b62a976`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at time of writing (read before merge) |
| Documentation Build | pending |
| Backend Tests | pending |
| API Types | pending (no route signature or response model changed; the endpoint returns a dict) |
| PR conventions | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The corrected spelling comes from the real lexicon; when nothing is found the typed query's
  real (empty) answer is returned.
- Personal data: clean. The query is logged at info level as it already was for every search; nothing is stored.
- Destructive data changes: none.

## Strengths
- Reuses the existing indexed trigram lookup rather than a second correction source.
- "Unavailable" stays distinct from "none": a failed or timed-out leg blocks the retry (#2124 semantics kept).
- Place-detected queries keep their promoted state/city on the retry.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `api/routes/search.py` `_as_typed_total`: when the documents leg corrected on its own and the full retry then finds
  nothing, the first response is returned with its self-corrected transcripts and `corrected_query: null`; the
  transcript cards still carry their per-row `metadata.corrected_query`. Rare (the retry uses the same spelling), so left
  as is.
- A name found in no transcript can't be corrected, since the lexicon is built from transcripts. Noted in the PR as a
  decision.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/4141-…`, `Closes #4141`, issue has all four parts |
| Conventional Commits | ✅ | both commits, co-author trailer |
| No fabricated data | ✅ | |
| New Python in `packages/` | n/a | API route change only |
| dbt for transformations | ✅ | no SQL logic moved into Python; reads an existing public table |
| Naming / Keys / Calendar years | n/a | |
| Scope label matches filter | ✅ | retry keeps every filter; the note names the words searched |
| Match evidence on filtered tiles | ✅ | rows come from the same legs, with their `ts_headline` snippets for the corrected words |
| Docs | ✅ | `web_docs/docs/guides/unified-search.md` |
| Telemetry and logging | ✅ | retry runs inside the same traced legs; loguru line for the retry |
| Tests | ✅ | 7 API tests + 1 component test, each failing before the change |
| Shared libraries | n/a | no `packages/` change |

## Test Coverage
`tests/test_api_search_spelling_4141.py` (7 tests) and `SpellingCorrection.test.tsx` (2). Run locally:
`pytest tests -k search` → 137 passed, 4 skipped; `npx vitest run src/components/search` → 4 passed;
`npx tsc --noEmit` clean; `ruff check` adds no findings over main. Not checked against the warehouse (none reachable
from the cloud session), so the live "walt madddox" → "walt maddox" mapping depends on "maddox" being in
`event_document_lexicon`.

## Verdict
approve. Merge once the four required checks are green.
