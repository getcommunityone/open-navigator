---
pr: 4894
branch: feat/4887-vidnavigator-youtube-search
title: "feat(discover): search YouTube through VidNavigator alongside the Google API"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: python-packages-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(discover): search YouTube through VidNavigator alongside the Google API

## Summary
Channel discovery now runs the YouTube Data API search and VidNavigator's YouTube search (listing mode, 0.005 credits
per 20 videos) at the same time for each place, groups the video hits by channel, and passes every candidate through the
loader's unchanged acceptance gate. When the Google keys are out of searches, places no longer wait. Spend is capped per
billing period, answers are cached for 60 days, and the search stops for the run on account refusals. With no key,
discovery behaves exactly as before. The reviewer found two Important and five Minor issues on the first head. Both
Important issues and three of the Minor ones are fixed and tested in `ddac21df6`. The remaining two are small and listed
as nits. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 6 (+910 / -29, excluding this review file)
- Areas touched: packages (scrapers), web_docs, root `conftest.py`
- Commits:
  - 15a4e85a8 feat(discover): search YouTube through VidNavigator alongside the Google API
  - e8d450452 fix(discover): treat a discovery object built without __init__ as VidNavigator off
  - ddac21df6 fix(discover): cache VidNavigator answers, stop on refusals, keep paid results
- Range reviewed: `a42c06819..fa62e091b`

## CI Status
| Check | Status |
|---|---|
| Documentation Build | failed on `a87c6f232` (`<place> <state>` in the new page parsed as an MDX tag); fixed in `ddac21df6`, pass on `0bfe2e00a` |
| Backend Tests | failed on `0bfe2e00a`: `tests/test_telemetry_db.py::test_a_missing_instrumentation_package_warns_and_carries_on` errored because the new autouse fixture used `monkeypatch`. That made `monkeypatch` the first fixture set up and the last torn down, so the test's `sys.modules` patch outlived the `exporter` teardown. Fixed: the fixture sets and restores `os.environ` itself. Passes locally; re-running. |
| API Types | pass |
| Frontend Build | skipped (no frontend change) |
| PR conventions | pass |
| Trusted author | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The real VidNavigator key appears nowhere in the diff (checked against `.env`). The spend and cache files hold no key.
- Fabricated data in a served path: clean. No `api/` or `web_app/src/` change.
- Personal data: clean. The cache keeps public video ids, titles and channel names of public YouTube listings only.
- Privacy and data ethics: VidNavigator bills these calls as "residential requests", which suggests it reads YouTube
  through residential proxies. This repo does not rotate proxies itself. The owner approved using this vendor's search on
  2026-12-20 ("absolutely i think we should run in parrellel and use both now"), and the decision is recorded in
  `web_docs/docs/development/vidnavigator-youtube-search.md`. Not blocking.
- Nonprofit and neutral: not touched.
- Destructive or bulky data changes: clean. No database code in the diff, nothing under `data/cache/` deleted or committed.

## Strengths
- A failed or capped VidNavigator call returns `None` and is never treated as "searched, found nothing". Nothing is charged on failure.
- Every VidNavigator candidate still goes through the other-government check and the loader's `_searched_channel_rejection`.
- The root `conftest.py` turns VidNavigator search off for every test, so a loader's `load_dotenv` can't make the suite spend credits.
- Live check: Chatham County, GA, found "Chatham County Government TV Station" (19 of 20 videos) for 0.005 credits.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
Both found on the first head, verified by reading the code, and fixed in `ddac21df6`:
1. **Fixed.** `load_missing_county_channels.py` (the `quota_skipped` branch): a place whose Google search was skipped stays
   unchecked even when VidNavigator searched. Every later run would then buy the same VidNavigator answer again. This was
   bounded by the cap but wasteful. Fix: answers are cached for 60 days (`CACHE_DAYS`, the loader's recheck window), so the
   retry is free. Tests: `test_an_answered_query_is_served_from_the_cache_for_free`, `test_an_old_cache_entry_is_searched_again`.
2. **Fixed.** `vidnavigator_search.py` `_add_spend`: an `OSError` after a paid call went up through `asyncio.gather` and
   lost the results. The truncate-then-write could also leave an empty file. Fix: write a temp file under a lock, rename
   it, and log a failure without raising. Tests: `test_a_spend_file_that_cannot_be_written_keeps_the_paid_results`,
   `test_the_spend_file_is_written_whole`.

### 🔵 Nits / suggestions (Minor)
- **Fixed:** no circuit breaker on 401/402/403 or repeated failures. The search now stops for the run (3 tests).
- **Fixed:** `website_scrape+vidnavigator_search` would have lost the loader's equality-based `website_scrape` ranking bonus (`load_missing_county_channels.py:492`). A shared hit now keeps its method and gets `also_found_by_vidnavigator`.
- **Fixed (docs):** the page now says the search is on wherever `VIDNAVIGATOR_API_KEY` is in the environment, and how to turn it off.
- Open: `can_search()` checks before the call, so concurrent calls in one process can pass the cap by a few calls (about 0.005 credits each). Negligible.
- Open: the spend-file lock and write are blocking I/O inside the event loop. Each takes microseconds, once per paid call.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/4887-…`; `Closes #4887`; issue has all four parts; filed under OPS-2.1 in Jira |
| Conventional Commits | ✅ | All three commits, with co-author trailer |
| No fabricated data | ✅ | No served path touched |
| New Python in `packages/` | ✅ | `scrapers.youtube.vidnavigator_search`; nothing in `scripts/` |
| dbt for transformations | n/a | No SQL |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | No UI |
| Docs | ✅ | `web_docs/docs/development/vidnavigator-youtube-search.md`, kebab-case, frontmatter; linked from the quota page |
| Telemetry and logging | ✅ | loguru |
| Tests | ✅ | 27 new tests; each would fail on `main` (no module / no `vidnavigator=` argument) |
| Shared libraries | ✅ | `packages/scrapers/tests` plus every root and core-lib test importing discovery or the loader: 1,731 passed, 4 skipped |

## Test Coverage
`test_vidnavigator_search_4887.py` (27 tests, no network: `httpx.MockTransport` and a fake client) covers:
- request shape and the spend record;
- an empty answer vs a failed call;
- the cap, logged once;
- the period rollover on the 25th;
- the switches;
- the cache, including expiry;
- the stop rules;
- a spend-file write failure, and the whole-file write;
- grouping by channel;
- both searches overlapping in time;
- the domain-search merge;
- a shared hit kept once;
- other-government hits dropped;
- `searches_spent()`;
- no search once the website gave the channel.

Not covered: the loader's `places()` deferral with VidNavigator on. `searches_spent()` itself is tested, and `places()` is unchanged.

Run locally: the full `packages/scrapers/tests` suite plus its dependents passed, and `ruff check` is clean on the new
files with no new findings on the changed lines. The docs pages compile with `@mdx-js/mdx`.

## Verdict
approve-with-nits. Merge once Documentation Build, Backend Tests and API Types are green on the latest commit.
