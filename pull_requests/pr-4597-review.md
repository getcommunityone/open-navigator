---
pr: 4597
branch: perf/4586-discover-speedup
title: "perf(discover): read websites first and in parallel, trim handle guesses, batch loads, best-first order (#4586)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 75390b02e9da322b24f0c7943b61fc26d77f71eb
verdict: approve-with-nits
---

# PR Review

## Summary

Discover now reads each place's website first, up to 8 sites at a time with one request per host. A channel on the
website ends the search for that place. Handle guesses drop to the 6 templates that ever found a kept channel, found
channels load in batches in one process, and places run best first (by population) within each state. The
independent review raised two blocking findings. Both are fixed in 75390b02e:

1. **Stop lost the waiting batch.** The dashboard's Stop sends SIGTERM, and with no handler Python exited before
   `discover_one_state`'s `finally` could flush. `install_stop_handler()` (called in `main()` before the pass loop)
   maps SIGTERM to `KeyboardInterrupt`, so the batch loads and is stamped first. A new test sends a real SIGTERM to
   the test process and checks that the order is load, site stamp, checked stamp, with nothing for the next place.
2. **Best first was described as nationwide.** It is within each state only. The doc, the module docstring and the PR
   body now say that states run one after another, that the dashboard uses `--order checked`, and that
   `--order launch-first` is the closest to a nationwide order. The "1 to 2.5 days for the 10,000+ places" claim is
   removed.

Nits applied too: a `website_url` on youtube.com or youtu.be is no longer read by the pool, so youtube.com stays one
request at a time; the in-process loader rolls back after a failed stamp; the two new files are `ruff format`ted.

## Checks

- `pytest packages/scrapers/tests` (TEST_PG_DSN unset, no DB, no network): 1381 passed, 2 skipped.
- `packages/scrapers/tests/test_discover_speedup_4586.py`: 34 passed (was 25).
- Dependents (`tests/test_batch_job_*`, `tests/test_youtube_channel_*`, `tests/test_youtube_site_search_scrape.py`,
  `tests/test_log_tail_redaction_882.py`, `packages/core-lib/tests/test_target_url.py`): 272 passed, 5 skipped.
- `ruff check`: no new findings in the changed .py files. The counts match `origin/main` file by file
  (load_channel_candidates_to_catalog.py 2/2, youtube_channel_discovery.py 70/70, load_youtube_for_jurisdiction.py
  7/7, and so on). `ruff format --check` passes on the two new files.
- CI on the pushed head: still running when this was written. `Trusted author` fails because of the known issue
  #4598, not this PR.

## Rules (scraping, privacy, docs)

- **Scraping:** the `open-navigator` user agent, the VPN guard, the one home-line retry, and a stop on 403 or 429 are
  unchanged. There is one request in flight per host (by hostname), and Playwright renders are capped at 1.
  youtube.com requests stay one at a time in the main loop. No login, CAPTCHA or bot-check bypass.
- **Privacy:** no personal data is added. Only the place's population and a special district's staff count are read
  for ordering.
- **Big jobs:** the PR leads with the measured rate (33 to 90 places an hour), an estimate after the change (135 to 300
  an hour) and the total (86,431 places, 12 to 28 days). The ETA claim is now correct for the dashboard's order.
- **Docs:** `web_docs/docs/development/batch-jobs-discover.md` is updated in the same PR: the search order, speed, batched
  loads, Stop behaviour and per-state best first.
- **Data safety:** no writes to the database. Discover was not started, and no running process was touched.

## Nits

- `SiteReadPool` locks per hostname. A redirect to a shared host, or many towns on one vendor's subdomains, can still
  send concurrent requests to one server. Keying the lock on the registrable domain would be tighter.
- If Ctrl-C or Stop lands while a batch loads in `asyncio.to_thread` and the loader runs past `asyncio.run`'s 300 s
  executor join, `progress_conn` closes under the thread's stamps. That is safe (those places stay queued) but noisy.
  Joining the flush thread first would fix it.
- No test covers a flush triggered by `--load-batch-seconds` in the middle of a state. Size-triggered and end-of-state
  flushes are covered.
- `test_main_installs_the_stop_handler` checks `main`'s source text rather than its behaviour, because `main` needs a
  database. The SIGTERM behaviour itself is tested on `install_stop_handler`.
- A nationwide best-first order (one queue across states sorted by population, or the dashboard passing
  `--order launch-first`) would get the biggest places done first. That needs its own issue if wanted.
