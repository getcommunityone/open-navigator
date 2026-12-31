---
pr: 5752
issue: 5748
branch: feat/5748-primegov-reader
title: "feat(scrapers): read agendas and minutes from PrimeGov portals (#5748)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 2da89aaae0d2930d843f966e565e5eb57b1e8e60
verdict: approve-with-nits
---

# PR Review: read agendas and minutes from PrimeGov portals (#5748)

## Summary

A new reader takes meetings, agendas and minutes from the public list each PrimeGov portal uses for its own page. The document
addresses follow the portal's own script and opened as PDFs on five portals.

## Scope of Change

- **New:** `scrapers.platforms.primegov`, `--primegov-tenant` and 44 tests.
- **Changed:** the robots.txt rule and pace in `platforms/http.py`, the pace in `platforms/doctext.py`, `AGENTS.md` and the docs page.

## Findings

### 🔴 Blocking, fixed

1. The code and docs credited the owner with a decision that Claude had written in the issue. The owner was asked and said yes on
   2026-12-30, for the public lists and the agendas and minutes they link. `AGENTS.md` records exactly that.

### 🟡 Worth fixing, fixed

- The document reader paced itself at 1 second. It now keeps PrimeGov's 2 seconds.

### 🔵 Nits, left

- The list names a committee only by number, so the board name stays empty.
- Four portals returned no meetings for 2026. The reader can't tell an unused portal from one that moved.

## Rules checked

Scraping (names itself, one portal at a time, 2 seconds apart, stops on a login page, bot check, 403 or 429; tested), only the public
record is read past robots.txt (tested, lookalike hosts included), docs in the same PR, no private data.
