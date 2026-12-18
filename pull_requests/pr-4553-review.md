---
pr: 4553
branch: feat/4448-escribe-sweep
title: "feat(scrapers): eScribe in the vendor portal sweep, by DNS then the page (#4448)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 81aad2eea05aa64478ac44369eafa1921e619057
verdict: approve
---

# PR Review: vendor portal sweep, eScribe (#4448, second vendor)

## Summary

The sweep gains eScribe: guesses are checked in DNS first, a name that resolves is read once after its own robots.txt,
and its page must name the government and its state.

## Checks

- 16 tests pass (5 new, from a trimmed real page; no network or database); the Municode sweep tests still pass; ruff
  clean.
- A 50-place dry run: 232 DNS lookups in 13 s, one page read and correctly rejected (an Ontario county's portal).

## Rules

- Scraping: `open-navigator`, robots.txt per host (a disallow skips the host), 2 s between web requests, a 403, 429 or
  bot check stops the sweep; no login and no bot check bypass.
- Big jobs: sample timed; the full run (111,217 lookups, about 2 hours plus pages) is written down and not started.
- The CivicClerk path is unchanged in behaviour (its 11 tests pass as before).
- Bronze only; no served data changes. The fixture holds meeting-type names and a public venue address, no person.
- Docs in the same PR, including why IQM2 and PrimeGov wait on the owner.

## Nits

- None.
