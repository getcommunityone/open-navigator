---
pr: 5161
branch: fix/5160-landed-portals-stay-listed
title: "fix(scrapers): keep reading a meeting portal the website survey doesn't link"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 6d2aa54287b9a1f9222b215107f7d4fb8408b558
verdict: approve
---

# PR Review: fix(scrapers): keep reading a meeting portal the website survey doesn't link

Self-review by the agent that wrote the change.

## Summary

`--known-sources` now also reads the portals we already hold meetings from, so one the website survey can't see is no
longer dropped. Nine Legistar portals come back.

## 🔴 Blocking

None found.

## 🟡 Worth knowing

- A government that moves to another vendor keeps its old portal on the list. The cost is one light read per run.
- The scraping rules don't change: these are public meeting archives on allowed vendors, one request at a time per host,
  and a 403, 429 or bot check still stops the host.

## Nits

None.

## Checks

- New tests pass, with 215 tests in the related scraper files.
- The first count in the issue (32) was wrong and is corrected there: it compared CivicClerk hosts, not tenants.
