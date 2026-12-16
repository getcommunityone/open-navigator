---
pr: 3894
branch: feat/2327-place-images-loader
title: "feat(ingestion): load each place's Wikimedia Commons photo and credit into bronze"
author: claude (cloud worker 6)
reviewed_at: 2026-12-15
reviewer: coordinator (diff read in full; tests run)
verdict: approve-with-nits
---

# PR Review: feat(ingestion): Wikimedia Commons place photos into bronze

## Summary
This PR adds the first slice of #2327 (Refs). A package CLI picks each place's Commons file from the cached Wikidata results, banner first. It reads the credit fields from the Commons API with polite batching and lands one bronze row per place. It follows the owner's 2026-12-07 rule (no licence filter, credit always stored). Tests cover each step without network. Verdict: approve-with-nits.

## Scope of Change
- New: `place_images.py`, its tests, and `wikimedia-place-photos.md`. Changed: one section added to `citations.md`.

## CI Status
| Check | Status |
|---|---|
| Backend Tests (runs packages/ingestion/tests) | see PR checks |
| Other required checks | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The fixtures are invented and stay in tests, and the doc's counts are the issue's dated ones.
- Personal data: photographers' names as Commons publishes them for attribution, which their licences require. No private people.
- Destructive changes: none. The table is new and upserts are additive.

## Strengths
- The credit line's inputs (author, licence, licence URL, Commons page) are stored for every photo.
- Polite API use: 50 titles a request, a delay between requests, the open-navigator user agent, and a stop on a 403 or 429.
- The Artist HTML is reduced to plain words, so no markup reaches a page.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- If two places share one file, Commons is asked once and both get a row. That is correct, but worth knowing when counting.
- The PK is `wikidata_id`, not the jurisdiction. The mart joins on FIPS or GNIS, as the issue plans.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| New Python in packages/ | ✅ |
| Scraping and API politeness | ✅ |
| No invented images | ✅ (none served; the header falls back to plain) |
| Docs with the change, citation added | ✅ |

## Test Coverage
8 tests, passing locally.

## Verdict
approve-with-nits. Merge once the required checks are green.
