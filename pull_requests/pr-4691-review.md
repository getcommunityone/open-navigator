---
pr: 4691
branch: perf/4686-one-yt-search-per-place
title: "perf(discover): one YouTube search per place, entity-ordered queue, split ETAs (#4686)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: 5ceda9124eef8922b599afa92e51e5080c147b8e
verdict: approve-with-nits
---

# PR Review: perf(discover): one YouTube search per place, entity-ordered queue, split ETAs (#4686)

## Summary
Limits Discover to at most one YouTube API search per place (domain search only when a usable website host exists; name search only otherwise), updates `best_first()` to rank never-checked before rechecks then counties -> cities -> school districts -> towns/townships -> special districts then population descending, adds `site_checked`, `waiting_for_search`, `site_checked_24h`, `site_eta_hours`, and `search_eta_hours` to `StageReportRow` / `ALL` rollup and `api.types.ts`, renders separate counts/ETAs in `DiscoverPaceDetails` with fallback for older payloads, and updates `batch-jobs-discover.md`. Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 13 (+301 / -53, excluding bot review file; `api.types.ts` `+19`)
- Areas touched: packages/scrapers / api / web_app / tests / web_docs
- Commits: `5ceda9124` perf(discover): one YouTube search per place, entity-ordered queue, split ETAs (#4686)

## CI Status
| Check | Status |
|---|---|
| Trusted author | Pass |
| PR conventions (`Write pull_requests/pr-N-review.md`) | Pass |
| PR conventions (`linked issue`) | Pending at review time |
| CI - Build & Test checks | Pending at review time (must pass before merge) |
| CodeQL | Pending at review time (must pass before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (test fixtures labeled as synthetic rows; dashboard counts come from `bronze.*_scraped` timestamps).
- **Personal data / Privacy and data ethics:** clean.
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean.

## Strengths
- Cuts YouTube API search quota spend roughly in half for places with usable websites while retaining domain-search corroboration.
- `fetch_missing_jurisdictions` emits both `entity` and `jurisdiction_type` matching `_BEST_FIRST_ENTITY_RANK`; stable tiebreak preserves queue order.
- Follows existing `discover_last_at_sql` column-existence pattern for pre-#3072 DBs (`site_chk`).
- Clean backward-compatible UI fallback when older summary payloads omit `site_checked` / `waiting_for_search`.
- Pipeline admin page exception (`AGENTS.md`, #3473) applies to Batch jobs Discover metrics.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/scrapers/src/scrapers/youtube/youtube_channel_discovery.py:415`: a schemeless `homepage_url` (e.g. `"city.gov"`) produces an empty `urlparse().netloc` and safely falls back to the name search.
- `web_app/src/lib/api.types.ts`: open PR #4690 edits a different schema (`DecisionMapPin` vs `StageReportRow`); whichever merges second should merge `origin/main` cleanly and verify `API Types (OpenAPI -> TypeScript)`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `perf/4686-one-yt-search-per-place` (slug 23 chars <= 40); `Closes #4686`; Jira Attributes table (`OPS` / `OPS-2.1`) |
| Conventional Commits | Yes | `perf(discover): ...` |
| API types synced | Yes | Regenerated via `export_openapi.py` + `openapi-typescript` (`+19` lines) |
| Docs | Yes | Updates `web_docs/docs/development/batch-jobs-discover.md` |
| Tests | Yes | `pytest` `81 passed`; `vitest` `7/7 passed`; `ruff` clean on modified lines |
| Author trust | Yes | `jcbowyer` (`Trusted author` passed) |

## Test Coverage
- Reported locally: `pytest` (5 test files, `81 passed`), `vitest run src/components/batch/DiscoverPaceDetails.test.tsx` (`7/7 passed`), `ruff check --select F,E9,W6` clean on modified lines.
- Pending in CI: full required suite including `Frontend Build (TypeScript + Vite)` and `API Types (OpenAPI -> TypeScript)`.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit.
