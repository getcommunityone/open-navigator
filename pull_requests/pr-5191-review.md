---
pr: 5191
branch: feat/2288-transitionalhousing
title: "feat(shelters): land transitionalhousing.org listings in bronze (#2288)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: coordinator
head_sha: e3f874f655b7b17cb02ef386cd893f23cf290f52
verdict: approve-with-nits
---

# PR Review: feat(shelters): land transitionalhousing.org listings in bronze (#2288)

## Summary
Adds a package CLI, `python -m ingestion.shelters.transitionalhousing`, that walks the site's state and city pages and
lands each listing's schema.org JSON-LD in `bronze.bronze_transitionalhousing_listing`. It honours the site's
`Crawl-delay: 10` (and refuses a lower `--delay`), never requests the disallowed `/li/` pages, keeps no email, and skips
(and retries later) any city page whose listing links and JSON-LD blocks don't pair up. Tests cover parsing, pairing,
privacy, resume and the `/li/` rule; a live one-city dry run worked. This is step 1 of the split checklist in #2288, so
the PR says `Refs`. Approve with nits.

## Scope of Change
- Files changed: 3 (+~480 / -2): loader, tests, `homeless-resources.md`
- Areas touched: packages (ingestion), web_docs
- Commits: e3f874f65 feat(shelters): land transitionalhousing.org listings in bronze (#2288)
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | read with `gh pr checks 5191 --required` before merge |
| Local: pytest (transitionalhousing + womenshelters, 15) | pass |
| Local: ruff check / format | clean |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The only email-like strings are fake fixtures in the test file.
- Fabricated data in a served path: clean (nothing served; bronze only).
- Personal data: clean. Organization fields only; no email kept (tested). Bronze holds the source's own records.
- Destructive changes: clean. Upserts only, no deletes.
- Scraping rules: identified as `open-navigator`, one request at a time, 10 s apart, 403/429 stop, no proxy, `/li/`
  never fetched. The site's privacy policy page has no clause against automated reading (checked 2026-12-24).

## Strengths
- Reuses `Fetcher` rather than copying it; a skipped city never marks its state done, so a rerun repairs it.
- Pairing by link order is guarded by a count check instead of a guess.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important)
None.

### 🔵 Nit (Minor)
- The loader imports `Fetcher` and `StopFetching` from `womenshelters.py`; a shared `shelters/_http.py` would be cleaner.
- A listing's `/li/` slug is paired by position with its JSON-LD block. If the site reorders one but not the other, the
  count check won't catch it. Name-vs-slug sanity check could be added in the dbt step.
- Content safety: bronze only here. The dbt step (#2288 step 2) must add the unsafe-text exclusion test before these
  rows reach `homeless_resource`.

## Compliance
Issue first: pass (Refs #2288, four parts present). Conventional Commits: pass. New Python in `packages/`: pass.
Docs with the change: pass. Tests: pass. Logging with loguru: pass.

## Verdict
**approve-with-nits**
