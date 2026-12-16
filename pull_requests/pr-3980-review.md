---
pr: 3980
branch: fix/2682-channel-refresh-cursor
title: "fix(scrapers): refresh YouTube channels from the newest publish time"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (no nested subagent)
verdict: approve-with-nits
---

# PR Review: fix(scrapers): refresh YouTube channels from the newest publish time

## Summary

The priority-state catalog refresh used `MAX(last_updated)` as the incremental cursor. That column is the time the row was written, and a refresh rewrites it, so an upload published after the newest stored video and before the rewrite was skipped. Tuscaloosa's newest stored publish time was 2026-11-17; a 2026-12-01 rewrite would hide the 2026-11-23 upload. The cursor is now `MAX(published_at)`. `python -m scrapers.youtube.channel_freshness` lists channels whose public RSS date is after that and exits 1 when any are behind. The tests cover the cursor, the behind rule, the gap between RSS reads, and the CLI exit. Approve with nits.

## Scope of Change

- Files changed: 5 (+360 / −15, excluding generated files)
- Areas touched: packages / web_docs
- Commits: `134cf6888` fix(scrapers): refresh YouTube channels from the newest publish time
- Range reviewed: `2f33f86b9..134cf6888`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | not reported yet (one-shot follows this review commit) |
| Documentation Build | not reported yet |
| Backend Tests | not reported yet |
| API Types | not reported yet |
| PR conventions | not reported yet |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. No keys, tokens, or credentialed URLs. The freshness command uses the existing loader database URL.
- Fabricated data: clean. The dates in the test are the issue's Tuscaloosa evidence (newest stored publish 2026-11-17, later upload 2026-11-23, rewrite 2026-12-01). The command prints dates it reads. It does not invent a count of stale channels.
- Personal data: clean. Output is state, jurisdiction id, channel id, and two dates.
- Destructive or bulky data changes: clean. The loader still upserts. The freshness command only reads bronze and the public RSS feed.

## Strengths

- The cursor change is the comparison the scraper already uses: an upload older than `published_after` is skipped, and a newer one is kept. Pointing `published_after` at `published_at` makes the 2026-11-23 upload fall on the keep side of a 2026-11-17 cursor.
- RSS reads are one channel at a time, with a 2 second gap, through the existing `open-navigator` RSS helper, which already requires the VPN.
- A feed that does not answer is left off the list.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `134cf6888` has no `Co-authored-by` trailer. The rubric asks for one when an agent wrote the commit. Non-blocking.
- The freshness check compares calendar dates, because the existing RSS helper returns `YYYY-MM-DD`. An upload later on the same calendar day as the newest stored video is not flagged. The Tuscaloosa gap was several days, which this catches.
- The December run's log was not opened. The pull request names the catalog loader as the job whose cursor caused the miss. That is the code path `youtube_run_priority_states_last_n.sh` uses when `CATALOG_FORCE` is unset.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/2682-channel-refresh-cursor`. PR says `Closes #2682`. Issue has Problem, Done when, Contract, Read first. |
| Conventional Commits | Yes | `fix(scrapers): refresh YouTube channels from the newest publish time`. Co-author trailer missing; see nits. |
| No fabricated data | Yes | See scans |
| New Python in `packages/` | Yes | `python -m scrapers.youtube.channel_freshness`. No new top-level `scripts/` file. |
| dbt for transformations | Yes | No warehouse transform. The read is the scraper comparing bronze to RSS. |
| Naming | Yes | No new columns |
| Keys | Yes | No new public model |
| Calendar years | Yes | Dates, not a year column |
| Scope label matches filter | Yes | Not a filtered page |
| Match evidence on filtered tiles | Yes | Not a result list |
| Docs | Yes | `web_docs/docs/development/data-freshness.md` |
| Telemetry and logging | Yes | `loguru` in the new module |
| Tests | Yes | `packages/scrapers/tests/test_channel_refresh_cursor_2682.py` |
| Shared libraries | Yes | `pytest` of the new module, 5 passed. The loader import pulls the existing scraper module. |

## Test Coverage

Covered: the cursor SQL is `MAX(published_at)` and a naive bronze timestamp is treated as UTC; a 2026-11-23 upload is after a 2026-11-17 cursor and before a 2026-12-01 write time; a newer RSS date and a missing bronze date are behind; a silent feed is not; one RSS call per channel id with a 2 second gap; the CLI exits 1 and prints the channel; the default state list matches the priority-state script.

Not covered: a live RSS fetch or a live catalog refresh. Those need the VPN and the warehouse. Run locally: `pytest packages/scrapers/tests/test_channel_refresh_cursor_2682.py` (5 passed). `ruff check` on the two new files passed after format.

## Verdict

approve-with-nits. Nothing blocking. Do not merge until Frontend Build, Documentation Build, Backend Tests, API Types, and PR conventions are green and the PR is mergeable.
