---
pr: 5186
branch: fix/5185-browser-wait
title: "fix(discover): start the browser time limit when a page gets its browser"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: python-packages-specialist subagent (read-only) and coordinator (independent reviewer, Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(discover): start the browser time limit when a page gets its browser

## Summary

The PR makes two fixes to Discover, both asked for in #5185.
1. The 60 s limit on a Playwright site-search render now starts once the page holds its browser slot, so a page waiting in line is no longer dropped unopened.
2. A place with a stored channel link now has its website read ahead in the shared pool. A refused link then no longer causes an inline read that held every finished place for minutes: 149 s for Union City NJ, over 200 s for Hoboken NJ.

Both fixes work as described:
- Each place is still yielded exactly once.
- One request at a time per host, the 403/429/bot-check stop and the VPN guard are untouched.
- Each of the two new tests fails when its change is reverted.

One should-fix doesn't block. Places whose stored link is accepted now get a website read that nothing uses. It is filed as #5194, together with the real-run timeout count the issue asked for. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 4 (+92 / -10, excluding this review file)
- Areas touched: packages (scrapers), web_docs
- Commits:
  - 5e6f42c69 fix(discover): start the browser time limit when a page gets its browser, not while it waits (#5185)
  - 845e20bb1 docs(pr-5186): auto-write rubric review [skip review]
  - 5878f7aa1 fix(discover): read ahead the websites of places with a stored channel link (#5185)
  - 6d7cf1f20 docs(pr-5186): auto-write rubric review [skip review]
  - 8e7346201 test(scrapers): check the quick place comes before the slow one, and review PR 5186 (#5185)
  - (reviewer) test(scrapers): drop the arrival-order check, batch order is not fixed (#5185)
- Range reviewed: `bcad7f234..6d7cf1f20`. The reviewer's own commits change only this file; the test is back as the author wrote it.

## CI Status

On 6d7cf1f20, before the reviewer's commit.

| Check | Status |
|---|---|
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| Documentation Build (Docusaurus) | pass |
| Frontend Build (TypeScript + Vite) | skipped (no frontend change) |
| PR conventions (linked issue) | pass |
| Trusted author | pass |
| CodeQL | pass |
| Docker Build Test | skipped (not required) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean (no `api/` or `web_app/` change).
- Personal data / privacy and data ethics: clean.
  - The scraper still identifies as `open-navigator`.
  - There is no new login, no proxy and no retry change.
  - A 403/429/bot check still stops: `fetch_html_via_playwright`'s `reason` handling is unchanged, and `SiteReadPool` is not touched.
- Nonprofit and neutral: clean (no reader-facing words).
- Destructive or bulky data changes: clean.

## Strengths

- The timeout change is small and correct.
  - `asyncio.wait_for` now wraps only the render, inside `async with slots`.
  - A timeout or cancel leaves the `async with` and releases the slot.
  - Each holder is still capped at 60 s, so the line drains.
- `reads_site_ahead` is used for both `open_site_reads` and `as_websites_arrive`, so the read-ahead set and the waiting set can't drift apart.
- `as_websites_arrive` still puts each row in exactly one place, either now or waiting. It pops a row when it yields it.
- `wait_ready` moves every finished key into `_taken`, so a read nobody takes can't stall the run, and `MAX_WAITING` drains.
- A refused stored link reaches `pool.get(key, url)`, which picks up the read already made. The site is not read twice.
- Both tests are real regression tests.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py:950-956`, used at `:1567` and `:1590-1593`: the website of a place whose stored link is accepted is read and then thrown away.
  - Trace: such a place takes the early `continue` at about `:1270`, before `pool.get`.
  - What that costs: each such read takes a pool slot and sends requests to a government host. They are polite (one at a time per host), but nothing uses them. `site_checked_at` isn't stamped, so the next run reads again, and the result stays in `SiteReadPool._tasks` until the pool closes.
  - It doesn't skip a place and doesn't break a scraping rule.
  - Filed as #5194 (Story OPS-2.1, SCRUM-3025): count the unused reads in the first run after merge, then read ahead only where needed or put the read to use.

### 🔵 Nits / suggestions (Minor)

- `packages/scrapers/tests/test_browser_wait_5185.py`, second test.
  - It reads the private `shared._pool._tasks`. Acceptable for a test.
  - Its real check holds: each place's read is done before the place is handed on.
  - The reviewer added a check that "quick" comes before "stored", and it failed in CI on 8e7346201. Taken out again.
  - Why it can't hold: with two places waiting, `wait_ready(at_least=min(ARRIVALS_AT_ONCE, 2))` waits for both reads. They come back as one set, and `best_first` keeps that set's arbitrary order between equal places.
- The PR body's "What changes" lists only the timeout fix. The stored-link read-ahead is in the commits and in `batch-jobs-discover.md`, but not in the body.
- Issue #5185's Done when asks for timeouts to be counted before and after in a real run. That can only happen after merge, so it moves to #5194.
- The wait for a browser is now unbounded by itself: with one browser and N pages in line, about N × 60 s. This is what the issue asks for. Each render is still capped, so the line always drains.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/5185-browser-wait`; `Closes #5185`; the issue has all four parts and a dated addendum for the second fix; follow-up #5194 is under OPS-2.1 |
| Conventional Commits | Yes | Every commit; agent co-author trailers present |
| No fabricated data | Yes | No served path touched |
| New Python in `packages/` | Yes | Nothing in `scripts/` |
| dbt for transformations | N/A | No SQL |
| Naming | Yes | `website_url` |
| Keys | N/A | No models |
| Calendar years | N/A | |
| Scope label / match evidence | N/A | No UI |
| Docs | Yes | `web_docs/docs/development/batch-jobs-discover.md` updated in the same PR |
| Telemetry and logging | Yes | loguru, unchanged |
| Tests | Yes | Both changes have a test that fails without them (verified) |
| Shared libraries | Yes | Full `packages/scrapers` suite run locally |
| Scraping rules (AGENTS.md) | Yes | One request per host, 403/429/bot-check stop, VPN guard all unchanged |

## Test Coverage

Run locally by the reviewer, with the worktree's `packages/*/src` on `PYTHONPATH` and `TEST_PG_DSN` unset:

- `packages/scrapers/tests/test_browser_wait_5185.py`: 2 passed.
- Each change reverted in a scratch copy, one at a time:
  - Main's `youtube_channel_discovery.py`: the first test fails, because pages 4 to 6 come back `None`.
  - Main's `load_missing_county_channels.py`: the second test fails with `KeyError: 'cities:stored:stored'`, because the stored-link place is yielded before its read starts.
- `packages/scrapers/tests` in full: 1,747 passed, 2 skipped.
  - One earlier run with `-x` failed `test_discover_offload_worker_4687.py::test_time_waiting_for_a_slot_does_not_count_against_the_timeout` under machine load.
  - That test uses 0.05 s sleeps against a 0.1 s limit and code this PR doesn't touch. It passed alone and in the full rerun.
- `ruff check`:
  - The new test is clean.
  - `load_missing_county_channels.py` is clean.
  - `youtube_channel_discovery.py` has 69 findings both on main and on this branch. None are new.
- Not tested here: a real Discover run. Taking the before-and-after timeout count is part of #5194.

## Verdict

**approve-with-nits.** Nothing blocks merging. The unused read-ahead and the real-run count are in #5194.
