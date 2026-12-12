---
pr: 3304
branch: fix/3302-crawler-lone-surrogate
title: "fix(scrapers): portal crawl no longer stops on a lone Unicode surrogate (#3302)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (read-only agent)
verdict: approve-with-nits
---

# PR Review: Portal crawl survives a lone Unicode surrogate (#3302)

## Summary
`_strip_nul` now also repairs lone UTF-16 surrogates, and `meeting_row` / `caption_row` run every value through it.
JSON is built with `ensure_ascii=False` so surrogates stay real characters that the repair can reach. I checked the
`utf-16` `surrogatepass` round trip: a valid split pair rejoins to its character, and a lone half (start, middle or end
of a string) becomes U+FFFD. The regression test passes locally. Only nits remain.

## Scope of Change
- Files changed: 2 (+~70 / -8)
- Areas touched: packages (scrapers)
- Commits:
  - d08a90b73 fix(scrapers): portal crawl no longer stops on a lone Unicode surrogate (#3302)
- Range reviewed: `origin/main...HEAD` (head d08a90b73, before the review commit)

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | pending when read (all queued) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. No served-path change; bronze text is kept whole except for undecodable characters.

## Strengths
- The repair is applied only when `encode("utf-8")` fails, so ordinary text is untouched and cheap.
- Wrapping the whole row tuple covers every text column (URLs, uid, titles), not just the ones that were listed.
- Test covers pair, lone half, NUL, nested JSON in `raw`, `votes_json`, cues and captions, and asserts the row encodes to UTF-8.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `store.py` `_json`: `json.dumps` escapes a NUL inside a nested value as the six characters `\u0000`, so `_strip_nul` on the dumped text does not remove it, and Postgres `jsonb` rejects `\u0000`. Verified with `json.dumps('a\x00b', ensure_ascii=False)`. This predates the PR (the old `ensure_ascii=True` did the same) but is the same failure class; consider stripping NUL from the values before dumping, or `.replace("\\u0000", "")` on the text. Worth an `action-item` issue.
- `ruff check` reports 9 findings in `store.py` (UP035, UP045, UP017); the file had 10 on `main`, so none are new.
- A lone half becomes U+FFFD, so the text is altered silently; a `logger.debug` count would help trace source quality. Optional.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `Closes #3302`, branch `fix/3302-...` |
| Conventional Commits | Pass | |
| New Python in `packages/` | Pass | |
| Tests | Pass | Regression test would have failed before (UnicodeEncodeError) |
| Docs with change | Pass | Internal fix, no contract or behaviour doc affected |
| Shared libraries | Pass | Scrapers store tests run; dependents only call the row builders |

## Test Coverage
Ran locally: `packages/scrapers/tests/test_platforms.py -k "store or surrogate"` 2 passed. Full-package and dependents' tests not run.

## Verdict
approve-with-nits. Merge once the required CI checks go green.
