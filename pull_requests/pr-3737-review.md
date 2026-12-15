---
pr: 3737
branch: fix/2749-catalog-stored-channels
title: "fix(discovery): catalog falls back to stored channels and auto unions its sources"
author: cloud worker 6 (Claude Code)
reviewed_at: 2026-12-15
reviewer: data-dbt-specialist subagent (read-only) and coordinator, against .claude/review-rubric.md
verdict: approve-with-nits
---
# PR Review: fix(discovery): catalog falls back to stored channels and auto unions its sources

## Summary
New `scrapers.youtube.catalog_channels` gives the YouTube catalog a `stored` channel source. It also adds a registry
source, a per-place merge, and a check for places with a channel from any source. Before, the per-place catalog
skipped places whose channel was known only from their own videos, and `auto` stopped at its first source that
returned rows. The subagent found no blocking defects and two should-fix items: an excluded-set full scan on every
place, and a pre-filter that didn't match the fallback. Both are fixed in the second commit, with tests. Approve
with nits.

## Scope of Change
- Files changed: 7 (new module, loader, run script, 2 tests, 2 docs)
- Areas touched: packages (scrapers) / tests / web_docs / .claude/commands (nightly-crawl workflow doc)
- Commits: fix(discovery): catalog falls back to stored channels and auto unions its sources; fix(discovery): one excluded-channel scan per run; per-place fallback reads the auto union
- Range reviewed: `origin/main..fix/2749-catalog-stored-channels`

## CI Status
| Check | Status |
|---|---|
| Frontend Build / Documentation Build / Backend Tests / API Types | see PR checks on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. Reads only; no writes or deletes. Synthetic test rows.

## Strengths
- Gated means the same as the served feed's rule (`bronze_youtube_channel_classification`), not a new definition.
- Legacy video ids (`municipality_<geoid>`, `c-<ST>-<geoid>`) map to the canonical place by equality joins, as the batch plan does.
- Each source failure rolls back its own transaction. The old code could hit `InFailedSqlTransaction` after a failed verified query.
- The pre-filter's count goes to stderr, so the TSV the shell loop reads is unchanged.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None left. Fixed in commit 2:
- `catalog_channels.py`: the excluded-channel set was rebuilt by a full `GROUP BY` scan on every place. It is now computed once per loader (`excluded_channel_ids`), and a test checks this.
- `youtube_run_priority_states_last_n.sh` / loader: the pre-filter counted verified and registry channels, but the per-place fallback read only stored ones. The fallback now reads the same union, and a test checks this.
### 🔵 Nits / suggestions (Minor)
- A state-wide `counties-scraped`/`municipalities-scraped` run has no fallback, matching the issue's per-place scope. `data-freshness.md` says so.
- `.claude/commands/nightly-crawl.md` changes only to describe the channel sources. It isn't an agent rule in `AGENTS.md`'s sense.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/2749-...`, `Closes #2749` |
| Conventional Commits | ✅ | |
| New Python in `packages/` | ✅ | new module under packages/scrapers; nothing in `scripts/` |
| dbt for transformations | ✅ | selection queries for an ingestion run (orchestration), no served transformation |
| Scraping rules | ✅ | no change to how YouTube is fetched |
| Docs | ✅ | data-freshness.md, nightly-crawl.md |
| Tests | ✅ | db test on a real Postgres + unit tests |
| Shared libraries | ✅ | packages/scrapers tests: 993 passed |

## Test Coverage
`REQUIRE_DB_TESTS=1 pytest tests/db/test_catalog_stored_channels_2749.py` (6 passed), `pytest packages/scrapers/tests`
(993 passed), `bash -n` on the script. No real catalog crawl (needs YouTube, the VPN and the warehouse).

## Verdict
approve-with-nits: merge when the required checks are green.
