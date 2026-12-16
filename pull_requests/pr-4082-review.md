---
pr: 4082
branch: feat/2110-ballot-pdf-lists
title: "feat(ingestion): read PDF ballot-measure lists in the location finder"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: python-packages-specialist subagent (read-only) and coordinator (cloud worker 4)
verdict: approve-with-nits
---

# PR Review: feat(ingestion): read PDF ballot-measure lists in the location finder

## Summary
The ballot-location finder now follows ballot-worded PDF links, at most 5 a run. `PoliteFetcher` extracts a PDF's
text with `pypdf`, and the finder and validator treat it like a page, so past measures are matched inside PDF lists
too. A PDF it can't read counts as having no measures. The reviewer found nothing blocking and two should-fix items,
both fixed in the review commit with tests: `pypdf` wasn't declared by `packages/ingestion`, and a huge PDF was
downloaded whole before the 15 MB cap applied. Its nit (PDFs counted at enqueue, not fetch) is fixed too. No crawl was
run. Verdict: approve with nits.

## Scope of Change
- Files changed: 8 (+~290 / -14), plus this review
- Areas touched: packages (ingestion), uv.lock, web_docs
- Commits: 2437f8e feat(ingestion): read PDF ballot-measure lists in the location finder; the review commit (fixes, tests and this file)
- Range reviewed: `fe1733e2b..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read on the head commit before merge |
| Documentation Build | read on the head commit before merge |
| Backend Tests | read on the head commit before merge |
| API Types | read on the head commit before merge |
| PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The test PDFs name a made-up state and measures.
- Personal data: clean. These are official measure lists from government hosts only.
- Destructive data changes: none.

## Strengths
- Scraping rules are unchanged: the same fetcher, user agent, pacing, robots handling and 403/429 stop apply to PDFs.
- `pdf_text` never raises, and an unreadable PDF lowers recall rather than guessing a location.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed: `packages/ingestion/pyproject.toml` didn't declare `pypdf` (only the root `requirements.txt` did), so an
  environment built from the package would read every PDF as empty. Added `pypdf>=6.21.4`; `uv.lock` refreshed
  (2 lines).
- Fixed: `find.py` `PoliteFetcher._get` used a non-streaming GET, so a huge PDF was held in memory before the cap.
  `_read_capped` now streams, refuses a `Content-Length` over `MAX_PDF_BYTES`, stops reading at the cap, and a cut-off
  PDF reads as empty (`test_polite_fetcher_never_reads_past_the_pdf_cap`).
### 🔵 Nits / suggestions (Minor)
- Fixed: `find_candidates` counted PDFs when queued, so the cap could keep an earlier, lower-scoring PDF over a better
  one. PDFs are now counted when fetched, and the queue is by score, so the best ones are read
  (`test_the_best_pdfs_are_the_ones_fetched`).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/2110-…`, `Refs #2110`; the issue has all four parts |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | Scan clean |
| New Python in `packages/` | ✅ | `ingestion.ballot_locations.pdf` |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Scope label / match evidence | n/a | No UI |
| Docs | ✅ | `ballot-measure-locations.md` |
| Telemetry and logging | ✅ | loguru |
| Tests | ✅ | 10 new; the existing finder test is updated for the new behaviour |
| Shared libraries | ✅ | All 43 ballot-location tests pass; the `packages/ingestion` suite runs in Backend Tests |

## Test Coverage
Local: `pytest packages/ingestion/tests/test_ballot_location_*.py` (43 passed); `ruff` clean. Not run: a real crawl
(owner's machine).

## Verdict
approve-with-nits: merge once the four required checks are green.
