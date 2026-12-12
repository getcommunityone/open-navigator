---
pr: 3359
branch: fix/394-suiteone-portal-moved
title: "fix(scrapers): a retired SuiteOne portal stops the scrape and doctext with a plain error (#394)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: python-packages-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(scrapers): a retired SuiteOne portal stops the scrape and doctext with a plain error (#394)

## Summary

When a SuiteOne portal is gone, the scrape and `doctext` now stop with a plain error and exit 2. Before, the scrape
showed a raw vendor 403 and `doctext` failed all 2,129 documents.

- A redirect off the portal host raises `PortalMovedError`.
- An HTTP error on the listing is logged plainly.
- `doctext` stops at the first SuiteOne link that leaves its host, or after 5 failed downloads in a row from one host.

The reviewer found three real problems in the first commit. All three are fixed in `34b111add`, each with a regression
test:
- the OCR pass would have aborted on legitimate CDN redirects from other sources;
- corrupt PDFs counted as download failures;
- HTML responses reset the counter.

Tuscaloosa's current source (CivicClerk) is recorded in the issue and the guide, and the remaining crawl work stays
in #2261. The verdict is approve-with-nits: nothing blocks.

## Scope of Change
- Files changed: 5 (+463 / -23, excluding this review file)
- Areas touched: packages (scrapers), web_docs
- Commits:
  - 459e5edc5 fix(scrapers): a retired SuiteOne portal stops the scrape and doctext with a plain error (#394)
  - 91f3b19a9 docs(pr-3359): auto-write rubric review [skip review]
  - 34b111add fix(scrapers): doctext's breaker counts only downloads, per host, and checks only SuiteOne links (#394)
- Range reviewed: `fc580a2a0..76b87455a`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | Running on the head commit; read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (pattern scan of added lines; pre-commit secret hooks passed).
- Fabricated data in a served path: clean. No `api/` or `web_app/src/` changes.
- Personal data / privacy: clean. The scraper still identifies as `open-navigator`. It now stops on a 403 or 5xx
  instead of retrying, which is what the scraping rules ask for.
- Destructive data changes: clean. No deletes. Text already extracted is kept: rows are committed one by one, and
  the select skips extracted URLs.

## Strengths
- A moved portal is reported as moved, before `raise_for_status` can show the vendor's 403.
- Stopping writes no `error` row for the document that stopped the pass, so a later pass on a revived portal retries it.
- `get_with_direct_fallback` returns a response whose `.url` is the final URL, so the host check also works on the
  home-line fallback path (verified in `net/direct.py`).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
Fixed in `34b111add`, kept here as a record:
- `suiteone/doctext.py` `run_ocr`: `_OCR_SELECT` reads every source in `bronze_meeting_document_text`, not only
  SuiteOne. The off-host check would have aborted the pass on a crawled document redirected to a CDN. The check now
  applies only to `*.suiteonemedia.com` links. Test: `test_ocr_pass_ignores_redirects_and_mixed_host_failures_from_other_sources`.
- `suiteone/doctext.py` breaker: any exception counted, corrupt-PDF parse errors included, so 5 bad PDFs in a row
  would have stopped a healthy portal. Only download failures count now. Test: `test_corrupt_pdfs_do_not_trip_the_breaker`.
- `suiteone/doctext.py` breaker: a `not_pdf` response reset the counter, so a same-host stub page answering 200 HTML
  would never trip it. It counts as a failed download now. Test: `test_html_where_a_pdf_should_be_trips_the_breaker`.

### 🔵 Nits / suggestions (Minor)
- `suiteone/portal.py` `scrape_portal_history`: the per-body `fetch_events_group` POSTs get no host check. The root
  listing is checked first and catches a moved portal, so the risk is low.
- `suiteone/scrape.py` `main`: connect and timeout errors (`httpx.ConnectError`, `httpx.TimeoutException`) still end
  in a traceback, as before. Only status errors and moved portals get the plain message.
- `doctext.py` imports the private helper `_bare_host` from `portal.py`. It could become public if a third module
  needs it.
- `portal.py` and `doctext.py` keep their older `Optional[...]` annotations, which ruff's `UP045` flags. They predate
  this PR.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/394-…`; `Closes #394`; the issue has all four parts |
| Conventional Commits | Yes | Co-author trailer on agent commits |
| No fabricated data | Yes | No served path touched |
| New Python in `packages/` | Yes | All changes in `packages/scrapers`; no `scripts/` |
| dbt for transformations | n/a | No SQL logic added |
| Naming / Keys / Calendar years | n/a | No models or columns |
| Docs | Yes | `web_docs/docs/guides/crawling-meetings-nationwide.md` updated in the same PR |
| Telemetry and logging | Yes | `loguru` |
| Tests | Yes | 10 new tests, each of which fails on `main` |
| Shared libraries | Yes | The whole `packages/scrapers` suite ran: 754 passed, 2 skipped |

## Test Coverage
- `pytest packages/scrapers/tests` from the repo root: 754 passed, 2 skipped.
- The new tests in `test_suiteone_portal_moved.py` cover:
  - redirect off host; same host; `www.` difference;
  - `fetch_listing` raising moved instead of 403;
  - `doctext` making one request and no writes on a moved portal;
  - stopping after 5 consecutive 500s;
  - both CLIs exiting 2;
  - corrupt PDFs not tripping the breaker;
  - HTML-for-PDF tripping it;
  - the OCR pass ignoring legitimate off-host redirects and failures spread across different hosts.
- Live dry run against the real portal: one request, then a plain "answered HTTP 500" error and exit 2.
- The docs build was not run locally; the Documentation Build check covers it.

## Verdict
approve-with-nits. Nothing has to change before merge. The nits are optional.
