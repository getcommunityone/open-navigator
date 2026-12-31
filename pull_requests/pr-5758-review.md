---
pr: 5758
issue: 4448
branch: fix/4448-civicplus-forwards
title: "fix(scrapers): the CivicPlus agenda search follows a site to its www address (#4448)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 4d0715d6f9a0381642d07ca1290f74aa895a5329
verdict: approve-with-nits
---

# PR Review: the CivicPlus agenda search follows a site to its www address (#4448)

## Summary

A small fix to one search, found by timing a sample before the full run. Each change has a test, a forwarding loop included.

## Scope of Change

`vendor_sweep.py`, its CivicPlus tests and the docs page. Other vendors' searches don't change.

Added later the same day: a town's site that refuses the VPN gets one try from the home line (#2555). Of the 18 sites that refused the
first run, 9 answered from the home line and 9 refused again.

## Findings

- 🔴 Blocking: none.
- 🟡 Worth fixing: none left. The ignored Crawl-delay was found and fixed here.
- 🔵 Nit: a site that forwards to a different name (an old .org to a new .gov) is still a miss. The website rule (#5738) mostly gives the new name first.

## Rules checked

Scraping: names itself, one request at a time, robots.txt by the owner's rule for government sites (#2736), Crawl-delay waited, no
login, stops on a bot check, 403 or 429. Docs in the same PR.
