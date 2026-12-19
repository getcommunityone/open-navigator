---
pr: 4685
branch: perf/4684-discover-auto-site-pool
title: "perf(discover): size the website-read pool from the machine's free resources"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 5c9bf302d803a8b892ef0eee3f8c7635ce378df4
verdict: approve
---

# PR Review: perf(discover): size the website-read pool from the machine's free resources

## Summary

Automated review (#648) for PR #4685 on `perf/4684-discover-auto-site-pool`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/discover_speed.py`
- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `packages/scrapers/tests/test_discover_site_pool_auto_4684.py`
- `web_docs/docs/development/batch-jobs-discover.md`

## CI Status

See the PR checks on `5c9bf302d803`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**

## Agent review (Claude Code, 2026-12-19)

Checked by hand against `.claude/review-rubric.md`:

- **One request per host:** the host lock is still taken before a pool slot (`async with lock:` then the
  `Condition` wait), so a bigger pool never sends two requests to one host. Tested after a resize.
- **Shrinking:** `resize` only changes the limit; running reads finish and release their slot under the condition,
  and waiting reads start when `_active < size`. A read cancelled while waiting never took a slot; one cancelled
  mid-read releases it in `finally`.
- **Defaults:** the CLI default is now `auto` (8 to 32); `discover_channels` and `discover_one_state` keep 8 for
  callers that pass nothing. The batch launcher passes no `--site-pool`, so dashboard runs get `auto`.
- **Load:** prefetch stays at twice the pool size, so at 32 up to 64 reads are queued ahead; they hold only the
  fetched HTML. The scraping rules (user agent, VPN guard, 403/429 stop, browser fallback one at a time) are unchanged.
- No data, schema, API or UI change; no paid compute.

Verdict stays **approve**.
