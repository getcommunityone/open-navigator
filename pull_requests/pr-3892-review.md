---
pr: 3892
branch: feat/2748-mtas-city-loader
title: "feat(ingestion): load the MTAS Tennessee city directory into bronze"
author: claude (cloud worker 6)
reviewed_at: 2026-12-15
reviewer: coordinator (small diff, read in full; tests run)
verdict: approve-with-nits
---

# PR Review: feat(ingestion): load the MTAS Tennessee city directory

## Summary
This PR adds the first slice of #2748 (Refs). It is a package CLI loader that parses the MTAS city export and upserts one bronze row per city, following the issue's contract. It reads the cached copy by default. `--fetch` makes one request with the honest user agent, which the scraping rules allow. A changed column layout is refused, not loaded silently. Tests cover parsing, the refusal, the upsert and the dry run. Verdict: approve-with-nits.

## Scope of Change
- New: `packages/ingestion/src/ingestion/mtas/{__init__,cities}.py`, `packages/ingestion/tests/test_mtas_cities_2748.py`, `web_docs/docs/data-sources/mtas-city-directory.md`.

## CI Status
| Check | Status |
|---|---|
| Backend Tests (runs packages/ingestion/tests) | see PR checks |
| Other required checks | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The fixture rows are invented and say so, and they stay in tests. No counts are claimed beyond the issue's dated 345.
- Personal data: none. City halls only.
- Destructive changes: none. The table is new and upserts are additive.

## Strengths
- One request at most, as `open-navigator`, cached, with no retry on a 403 or 429.
- Types match the contract (population is an integer, ZIP is text).
- New Python lives in `packages/` as a `python -m` CLI with loguru.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Without `--fetch`, `fetched_at` comes from the cached file's modified time. A sidecar `source.json` with the real fetch date would be exact, if the cache ever gets copied.
- `state_code` and `state` aren't in bronze, because the source is one state. The dbt model adds them, as CLAUDE.md asks.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| New Python in packages/, not scripts/ | ✅ |
| Scraping rules (honest UA, one request) | ✅ |
| Docs with the change | ✅ |
| Conventional Commits, branch names issue | ✅ |

## Test Coverage
4 tests, passing locally.

## Verdict
approve-with-nits. Merge once the required checks are green.
