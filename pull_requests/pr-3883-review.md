---
pr: 3883
branch: feat/2642-osm-data-center-footprints
title: "feat(data-centers): load OpenStreetMap data center outlines into bronze from one Overpass query"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 2)
verdict: approve
---

# PR Review: feat(data-centers): load OpenStreetMap data center outlines into bronze from one Overpass query

## Summary
First slice of #2642: a bronze loader for OSM data center outlines, built on the existing DeFlock loader pattern. It
sends one polite Overpass query, builds geometry exactly or skips the element, and has an idempotent upsert. Nothing was
run against Overpass or a warehouse; the parsing is tested offline. Verdict: approve.

## Scope of Change
-  4 files changed, 489 insertions(+)
- Areas touched: packages (ingestion), web_docs
- Commits: 0d34dd7b feat(data-centers): load OpenStreetMap data center outlines into bronze from one Overpass query
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at time of writing; see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data in a served path: none (bronze only; the test response is synthetic).
- Personal data: none (buildings and operators). Destructive: none (`CREATE TABLE IF NOT EXISTS`, upsert).

## Strengths
- Scraping rules: one request, open-navigator UA, stop on 403/429, no retry loop.
- Exact-or-skip geometry with skip counts logged, matching "nothing is guessed".

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `_dsn` duplicates `ingestion.deflock.cameras._dsn`; a shared helper could live in core_lib later.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch names issue | Yes | #2642 |
| New Python in packages/ as `python -m` CLI | Yes | |
| Loguru | Yes | |
| Scraping politeness | Yes | |
| Docs with the change | Yes | `citations.md` |

## Test Coverage
9 tests passed locally; no network.

## Verdict
approve.
