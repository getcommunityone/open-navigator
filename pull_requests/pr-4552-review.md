---
pr: 4552
branch: feat/4448-vendor-sweep
title: "feat(scrapers): sweep CivicClerk for governments' meeting portals by name and state (#4448)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 40da779b966eeaacc1837c8be9e24c10705a2397
verdict: approve
---

# PR Review: vendor portal sweep, CivicClerk (#4448, first slice)

## Summary

A new package CLI guesses CivicClerk tenants from each government's name and state and confirms them against the
tenant's events API; found portals go to bronze with `found_on = 'civicclerk_sweep'`.

## Checks

- 11 new tests (saved answer, mock transport, no network or database); the Municode sweep tests still pass; ruff clean.
- A 50-place dry run against CivicClerk: 91 requests in 3 min 15 s, 4 county portals found; no rows written.

## Rules

- New code lives in `packages/scrapers` as an importable module with a `python -m` entry point; nothing in `scripts/`.
- Scraping: identifies as `open-navigator`, one request at a time 2 s apart, robots.txt honoured (read once, as it is
  one file for every tenant), a 403, 429 or bot check stops the sweep; no login, no bot check bypass.
- Big jobs: the sample was timed and the full run (38,506 requests, about 23 hours, free) is written down and not
  started.
- No served data changes; bronze only. The fixture holds meeting names and notices only, no person.
- Docs in the same PR (`vendor-portal-sweeps.md`).

## Nits

- The survey's keep rule for `*_sweep` rows is left to the owner (guard hook); recorded in the PR and the doc.
