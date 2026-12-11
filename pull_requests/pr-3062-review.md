---
pr: 3062
branch: fix/2955-gov-robots-hearing-fetcher
title: "fix(data-centers): a government robots.txt Disallow no longer stops the hearing fetcher"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (independent reviewer agent)
head_sha: 8e90c664244ee276edbb0832dd7420e0399b20ff
verdict: approve-with-nits
---

# PR Review: fix(data-centers): a government robots.txt Disallow no longer stops the hearing fetcher

## Summary
`PoliteFetcher.allowed` in `ingestion.data_centers.community_events` now follows the owner rule of 2026-12-09
(#2736, AGENTS.md "Scraping", government sites). On a `.gov`, `.mil` or state/local `.us` host, robots.txt Disallow
rules no longer apply, and a 401/403 robots.txt counts as no robots.txt. On every host, a 429, a bot check, a 5xx or
an unreadable robots.txt still keeps the fetcher out, and `BLOCKED_HOSTS` is still checked first. The robots.txt
Crawl-delay is now honoured on every host. The change reuses the existing
`scrapers.state_directories.crawl.is_government_host`, and `communityone-ingestion` already declares
`communityone-scrapers` as a dependency.

I traced the logic and ran the tests. Done-when lines 1 and 2 are met. Line 3 (re-running the three Raleigh leads)
needs network access and the warehouse, and neither was allowed in this session. The PR says so plainly, but it still
says `Closes #2955`, and the follow-up exists only as PR text.

Verdict: approve-with-nits. Nothing blocks the merge, but the Raleigh re-run should get its own issue first.

## Scope of Change
- Files changed: 4 (+91 / -9): 2 Python, 2 docs
- Areas touched: packages (ingestion), web_docs
- Commits: `8e90c6642 fix(data-centers): a government robots.txt Disallow no longer stops the hearing fetcher`
  (`0feb094ea` is the CI bot's earlier review file, replaced by this one)
- Range reviewed: `8dab56ed0..8e90c6642`

## CI Status
| Check | Status |
|---|---|
| Backend Tests (Python) | pending when this review was written |
| Frontend Build | pending (no frontend change) |
| Documentation Build | pending |
| API Types | pending (no API change) |
| PR conventions | pending |
| CodeQL | pending |

The required checks must be green on the head commit before merge. Local runs are listed under Test Coverage.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys, tokens, credentialed URLs or `.env` content.
- **Fabricated data in a served path:** clean. Nothing in `api/` or `web_app/src/` changes. The Raleigh URL and the
  hearing text appear only in a test mock.
- **Personal data:** clean. Nothing personal is stored, logged or served.
- **Privacy and data ethics:** clean. The change does exactly what the rule asks:
  - the User-Agent is still `open-navigator-civic-data/0.1 (...)`, with no disguise;
  - a 429 or a bot check still stops the fetcher on government hosts;
  - Crawl-delay is honoured;
  - `BLOCKED_HOSTS` (sites whose terms forbid competitors) always wins;
  - the exception covers only `.gov`, `.mil` and state/local `.us` hosts, as `AGENTS.md` says (#2736). A plain
    `example.us` is still excluded.
- **Destructive or bulky data changes:** clean. No data, cache or warehouse changes.

## Strengths
- It reuses the single `is_government_host` predicate, so the crawler and the hearing fetcher can't drift apart on
  what counts as a government host.
- The `disallow_all` check runs before the government bypass. A rate-limited, bot-checked, 5xx or unreachable
  robots.txt therefore still blocks a government host, which keeps the "a 429 or bot check means stop" half of the rule.
- Redirects are still checked. `get()` calls `allowed(final)`, so a `.gov` page that redirects to a disallowed `.com`
  path is still refused.
- The tests cover each branch:
  - a `.gov` host with Disallow-all is fetched, and its Crawl-delay is waited on;
  - a `.com` host and a plain `.us` host with the same robots.txt are refused and never requested;
  - a 403 robots.txt lets a `.gov` host through and stops a `.com` host;
  - a 429 stops a `.gov` host;
  - `BLOCKED_HOSTS` wins.
- Both governed docs are updated in the same PR: the Fetch row in `data-center-hearings.md` and "Polite fetching" in
  `data-center-community-meetings.md`. The Raleigh fetch-failure line gets a dated note instead of being rewritten.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Done-when line 3 isn't met, yet the PR closes the issue, and the follow-up exists only in PR text.**
  - What's wrong: the PR body says `Closes #2955`. Its "Not in this PR" section defers two things: re-running
    `fetch_hearing_sources --lead <id>` for the three Raleigh leads, and updating the verified counts in
    `data-center-hearings.md` to match.
  - How it was verified: a search of open issues for "Raleigh" returns only #2955, so no follow-up issue exists.
    AGENTS.md says "Follow-ups become issues, not notes".
  - Fix: before merge, open an `action-item` issue for the Raleigh re-run and the count update, and link it from the
    PR. Alternatively, change the PR to `Refs #2955` so the issue stays open until the re-run is done.

### 🔵 Nits / suggestions (Minor)
- **`community_events.py:375`: Crawl-delay has no upper bound.**
  - What's wrong: `self._crawl_delay[host] = float(delay)` stores whatever integer robots.txt declares, and `_wait`
    then sleeps that long before every request to the host. A misconfigured `Crawl-delay: 86400` would hold up a
    `fetch_hearing_sources` run for a day on a single lead.
  - Who it affects: every `PoliteFetcher` user, including `fetch_hearing_sources`, `news_feeds.check_robots`,
    `structures` and the RSS/GDELT loaders.
  - How it was verified: I read `_wait` and `allowed`. The stdlib `RobotFileParser.crawl_delay` returns the integer as
    written. For comparison, the sibling crawler caps the delay at `MAX_CRAWL_DELAY_S = 30.0`
    (`scrapers/state_directories/crawl.py:52,96`).
  - Fix: when the declared delay is above a ceiling, skip the host with a warning instead of sleeping. Skipping still
    respects the site's delay, which silently capping it would not.
- **`data-center-community-meetings.md:75-76` says less than the other two descriptions.**
  - What's wrong: it says only that Disallow rules don't apply on government sites. It leaves out the refused (401/403)
    robots.txt case and the caveat that a 429 or bot check still stops the fetcher. `data-center-hearings.md` and the
    module docstring both state these. The new line also runs well past the page's usual wrap width.
  - Fix: add one clause so it matches `data-center-hearings.md`, and re-wrap the line.
- **Pre-existing lint findings, not from this PR.** `ruff check` reports 25 findings across the two files, with the
  same count and rules as on `origin/main` (UP045, FURB167, UP017, UP035, SIM113, and I001 in the test file's import
  block, which this PR doesn't touch). The PR adds none.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/2955-gov-robots-hearing-fetcher`; `Closes #2955`; the issue has Problem, Done when, Contract and Read first. The Raleigh re-run needs its own follow-up issue (see Should fix) |
| Conventional Commits | Pass | `fix(data-centers): ...`, with the co-author trailer |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | Pass | Only `packages/ingestion` changes; nothing in `scripts/` |
| dbt for transformations | N/A | No SQL or transformation logic |
| Naming | N/A | No models or tables |
| Keys | N/A | No `public` models |
| Calendar years | N/A | No year fields |
| Scope label matches filter | N/A | No UI |
| Match evidence on filtered tiles | N/A | No UI |
| Docs | Pass | Both governed pages under `web_docs/docs/development/` are updated; no new root `.md` |
| Telemetry and logging | Pass | Uses the existing `loguru` logging; no new logging needed |
| Tests | Pass | `test_government_host_ignores_robots_disallow_but_com_does_not` and `test_government_host_refused_robots_does_not_stop_it_but_429_does` would both fail on `main`, where `allowed()` returns False for a `.gov` robots.txt that disallows everything or returns 403 |
| Shared libraries | Pass | Ran the ingestion tests for every data-center module that uses `PoliteFetcher`, plus the scrapers crawl test that covers the shared predicate |
| Privacy / scraping (AGENTS.md) | Pass | Matches the #2736 government-site exception exactly; identity, the 429/bot-check stop and `BLOCKED_HOSTS` are kept |

## Test Coverage
Run locally in the worktree with the repo `.venv` and `PYTHONPATH=packages/ingestion/src:packages/scrapers/src`:
- `test_community_events.py`, `test_local_news_sources.py`, `test_news_gdelt_resume.py`, `test_news_gdelt_gkg.py`,
  `test_load_hearing_tracker_leads.py` and `test_fetch_hearing_sources.py` (all in `packages/ingestion/tests/`), plus
  `packages/scrapers/tests/test_state_directory_crawl_home_line.py`: **123 passed**.
- `test_data_center_structures.py` plus every ingestion test that references `data_centers`: **162 passed**.
- `ruff check` on both changed files: 25 findings, the same count and rules as on `origin/main`; none new.
- Not run: the live Raleigh re-run (Done-when line 3). This session allowed no network fetches and no database
  writes, because a warehouse rebuild is running. No test in this range needs a live database.

## Verdict
**approve-with-nits.** The code change is correct, tested and matches the owner rule. Two things before merge:
- open an `action-item` issue for the Raleigh re-run and the verified-count update, or switch the PR to `Refs #2955`;
- let the required CI checks finish green.

The Crawl-delay ceiling and the doc wording are optional follow-ups.
