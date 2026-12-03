---
pr: 1645
branch: fix/1474-no-retry-403-vpn-bypass
title: "fix(scrapers): do not retry HTTP 403 from another interface in scrape_http"
issue: 1474
reviewed_at: 2026-12-03
reviewer: claude
head_sha: 73d159a
verdict: approve
---

# PR Review: do not retry HTTP 403 from another interface in scrape_http

## Summary

Removes 403 from the statuses `is_scrape_transport_or_vpn_failure` treats as retry-worthy, so a 403 gets one request and no retry from the home interface (AGENTS.md "Scraping": 403 or 429 means stop or back off). 407/502/503/504 and connection failures keep the retry. Signatures unchanged.

## Findings

- Blocking: none.
- Secrets, personal data, fabricated data, scraping scans: nothing added; no network use in tests (mock transports).
- Tests: the new test fails on the old code and passes now. Three existing tests used 403 as the retry trigger or asserted it was retry-worthy; they were updated to 503 or to the new contract, not skipped or removed, because they encoded the behaviour the issue asks to reverse.
- Docs: `scrape-vpn-direct-egress.md` updated.
- Nit: a saved direct-first host that gets 403 on the direct route still falls through to the normal route (#767). Out of the issue's stated contract; worth a follow-up if wanted.

## CI Status

Full local suite: 3757 passed, 79 skipped, 0 failed.
