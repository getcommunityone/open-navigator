---
pr: 3691
branch: fix/3689-discover-speed
title: "fix(scrapers): channel discovery skips a spent YouTube quota, dead hosts and search engines (#3689)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: agent review (Claude Opus 5.5, did not write the code); replaces the automated github-actions scan
head_sha: 471945e4b723da095b8b2a6bd0b2cec97d6405ca
re_reviewed_at: 2026-12-15
verdict: approve-with-nits
---

# PR Review: fix(scrapers): channel discovery skips a spent YouTube quota, dead hosts and search engines (#3689)

## Third review, 2026-12-15: commit 471945e4b

**Verdict: approve-with-nits.** R1 and R2 are fixed, with nothing else broken. R3 stays open as a follow-up: it records
nothing false, but it makes a restarted Discover run repeat work that `origin/main` skips, so track it before the next
long run. Reviewed: `7419c623e..471945e4b` and the code it could affect.

### R1: fixed
Reproduced with the real error body (HTTP 429, `rateLimitExceeded`, "Search Queries per day"), both keys refused, 50
places with two searches each:
- 2 search calls in all, one per key, with no wait. All 100 searches count as skipped.
- `channels.list` still answers on key 0. `youtube_api_key()` returns that key in this process and in a separate one.
- No shared state file is written.
- The same running instance searches again after the reset time.
- A 429 without "per day", or with a body that isn't JSON, waits 5 s once per key, then rests that key for at least a
  minute, for searches only.

The search set-aside lives in the pool object, so each state's run spends one refused search per key to learn it again.
That is cheap.

### R2: fixed
| Case | Result |
|---|---|
| Only caller cancelled | The check finishes and the slot clears. A caller joining meanwhile gets the result |
| All five callers cancelled | One check ran. The next dead host returned at once |
| First of three cancelled | The other two finished on one shared check |
| `asyncio.run` ends mid-check | It waits for the check's thread (1.5 s for a 1.5 s check). The next loop works |
| `loop.close()` with no cleanup | Python warns about pending tasks. The old slot is ignored and the next loop works |

### Why the new tests fail on the old code
Run against `7419c623e` in a separate copy: 4 failed, 36 passed.

| Test | Old failure | Right reason? |
|---|---|---|
| `test_search_per_day_429_leaves_the_key_usable_for_other_calls` | Stops at the "no wait, no retry" assertion (it waited 5 s) | Partly. It never reaches the assertions that matter, so I checked those on the old code: `channels.list` returned nothing, the shared key was `None` and the state file was written. Each would have failed |
| `test_search_allowance_is_per_key` | Calls were k0, k0, k2, k2: the needless retry | Partly, for the same reason |
| `test_retry_after_longer_than_the_cap_goes_to_the_next_key` | Retried k0 after the capped wait | Yes |
| `test_cancelling_the_first_caller_does_not_hang_later_dead_hosts` | `TimeoutError`, with the second caller stuck on the shared future | Yes, this is the R2 hang |

### 🟡 Should fix (follow-up, not blocking)

**R3. A restarted Discover run repeats places it already tried.**
`packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py:597-603`, selection at `:174-183`.
- *Better than `origin/main`:* a place whose search was refused is no longer recorded as "checked, no channel" for 60
  days.
- *Worse than `origin/main`:* those stamps are also what lets a restart pick up where the last run stopped. The launches
  of 13 and 15 December both found 0 places left in Alabama, Alaska, Arizona and Arkansas. With this PR, most places
  without a channel stay unstamped once searches run out, so a restart begins again at the first state and fetches those
  town sites again. There have been at least 15 Discover launches since 29 November, and auto-resume also relaunches with the same
  state list. A run that keeps restarting may not reach the later states.
- A run that isn't interrupted is not affected, and the stall check reads the log, not the stamps, so it won't kill a
  run for this.
- Until it is fixed, relaunch with only the remaining states. I found no open issue for it. `AGENTS.md` asks for one
  (`action-item`), with the new column in its Contract.

### 🔵 Nits
- `youtube_channel_discovery.py:118`: the comment still says later searches are skipped "for the run".
- `web_docs/docs/data-sources/youtube-discovery.md:552-553`: the list of where the rules live leaves out `dead_hosts`
  and `youtube_api_keys`. "Any other 429" should say "any other search 429"; a 429 on `channels.list` is logged and
  skipped, not retried.
- In the per-day test, put the shared-key assertions before the wait assertion, so a regression names the real problem.

### Description, docs and checks
- The PR description matches the code, including the 40 tests and what is left out. The doc page matches apart from the
  nit above.
- `packages/scrapers`: 979 passed, 2 skipped. Six related root test files: 56 passed, 2 skipped.
- `ruff check` against `origin/main`: no new findings in any changed file.
- Scans on the new commit: clean.
- CI on `471945e4b`: Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions and CodeQL pass. Docker
  Build was skipped (not required).

## Re-review, 2026-12-15: commit 10f3c2fb9

**Verdict at that commit: request-changes** (superseded by the third review above). Findings 1, 3 and 4 below are fixed. Finding 2 is fixed for searches, but the fix now
switches off the whole YouTube key, for every job, once its small daily search allowance is used. The new route check
also has a hang. Both fixes are small. Reviewed: `c282bc35e..10f3c2fb9`, then the PR against `origin/main`.

### What happened to the first review's findings

My own reproductions were rewritten for the new code (fake transports, no network).

| Finding | Result | Evidence |
|---|---|---|
| 1. Good hosts marked dead | Fixed | Blip with DNS still down at the check: 0 of 21 hosts skipped. Route down: not marked. One `googleapis.com` failure: the next 3 searches were sent and the failed one counted as skipped. Marks expire after 20 minutes |
| 2. Second key and daily reset | Fixed for searches; see R1 | Key 0 answers 429: key 1 is used. The same running instance searches again once the reset time passes |
| 3. Event loop frozen | Fixed | Longest loop stall during a 1 s check: 0.04 s |
| 4. Requests after a 403 or 429 | Fixed | 0 further requests, and no browser fetch |
| Nits | Fixed | Google Sites, Docs and Drive allowed; exception chain, docstring and doc page corrected |

A blip that ends before the check runs can still mark a good host, but only for 20 minutes and only in channel
discovery. That is acceptable.

### 🔴 Blocking

**R1. Running out of daily searches now sets the whole key aside, for every job on the machine.**
`packages/scrapers/src/scrapers/youtube/youtube_channel_discovery.py:1228-1237`.
After a second 429, `mark_exhausted` writes the key to the shared state file until midnight Pacific. But searches have
their own allowance, separate from the key's general units (`web_docs/docs/data-sources/youtube-api-audit.md:80-84`:
100 searches a day by default, against about 10,000 units). The real answer, from the Discover log on 14 December, is
HTTP 429, reason `rateLimitExceeded`, "Quota exceeded for quota metric 'Search Queries' and limit 'Search Queries per
day'". The key still works for everything else: between 04:12 and 05:01 the loader had 19 such search refusals, yet its
channel and playlist calls kept working on the API, with no yt-dlp fallback.
Reproduced: once both keys answer 429 on search, `channels.list` returns `None` in the same run, and
`youtube_api_key()` in any other process returns `None`.
At two searches a place, a default key reaches that after about 50 places. From then until midnight the video loader
falls back to yt-dlp, which is slower and sends more traffic to youtube.com, and `resolve_survey_youtube_links` skips
its API calls. On `origin/main` this 429 sets nothing aside.
Fix: keep a separate set-aside for searches (per key, until the same reset) and leave the general one to
`quotaExceeded` and `dailyLimitExceeded`. Treat "per day" in the message as a spent allowance, with no wait. Test that
`channels.list` still works after a search 429, using the real error body above.

**R2. If a caller times out during the route check, every later dead host in that run hangs.**
`packages/scrapers/src/scrapers/discovery/dead_hosts.py:151-164` (`_confirm_route`).
Cancellation is not an `Exception`, so `fut.set_result` never runs and `_inflight` stays pending. Every later failure on
that loop then waits on it forever. Reproduced: the first caller was cancelled mid-check; the next two dead hosts, with
the check now instant, both hung until their own timeouts, and neither was marked.
Two callers cancel this way: `rescan_homepage_channels.py:330` and `comprehensive_discovery_pipeline.py:182`, both after
90 seconds by default. A dead homepage takes about 60 seconds to fail before the check starts, so this is likely in a
long run. In the pipeline, each later town with a dead site then loses its API search too, because the whole step times
out. The Discover batch job sets no timeout there, so it isn't affected.
Fix: settle the future and clear `_inflight` in a `finally`, or share one `asyncio.create_task` that callers await
through `asyncio.shield`. Add a test that cancels the first caller.

### 🟡 Should fix

**R3. With the search allowance spent, places with no channel are never stamped as checked.**
`load_missing_county_channels.py:597-603`, reached through the new skip counts. This is the right reading of #3563, and
better than recording a false "no channel". But on `origin/main` these 429 places were stamped. At about 50 searched
places a day per key, most of the 35.2k places will stay unstamped, sort first in the next run, and have their sites
fetched again. Record the site check separately from the API search, or open an issue for it.

### 🔵 Nits
- `youtube_channel_discovery.py:1234`: the wait is capped at 30 s, so a `Retry-After` of 90 is retried after 30. If the
  API asks for longer than the cap, go to the next key instead.
- `dead_hosts.py:134-148`: each check makes 4 public-IP lookups (two `vpn_status()` calls). One before and a route table
  read after would do.
- The PR description still describes the first version (marks for the whole run, `scrape_http.py` registry, 22 tests).

### Answers to the points raised
- **Other users of `scrape_http.py`:** unchanged. Against `origin/main` the file only gains `is_search_engine_url`.
  `async_get_town_site` has two callers, both in `youtube_channel_discovery.py`. The shared browser fetch also refuses
  search engines and hosts currently marked dead.
- **`net/direct._retry_direct`:** it raises the same exception object with one extra attribute. Only `dead_hosts.py`
  reads that attribute, so nothing changes for the document, SuiteOne and shelter callers.
- **Known-good check:** one check per dead host, not per request. Ten dead hosts with three requests each made 10
  connections, all to `www.usa.gov`; the other two hosts are tried only if it fails. It is a bare TCP connection to
  port 443, closed at once: no TLS, no HTTP request, no page, so there is no user agent to send. Each failure takes tens
  of seconds first, so the rate is a few an hour. That is polite under `AGENTS.md`. While the route is unhealthy nothing
  is marked, so each failed request checks again.
- **The 429 wait:** yes, it counts as backing off: one wait (5 s without a `Retry-After`), one retry, then that key
  stops. It doesn't add up when searches stay refused: 50 places made 2 API calls and 2 waits with both keys out. It
  could repeat only if a retry succeeds and a later search is limited again.
- **Midnight reset:** yes, searches resume in a run already going. The key pool compares against the clock on every
  call.

### Checks
- `packages/scrapers`: 975 passed, 2 skipped. Six related root test files: 56 passed, 2 skipped.
- `ruff check` against `origin/main`: no new findings. `dead_hosts.py` and the new test file are clean.
- Scans on the new commit: clean.
- CI on `10f3c2fb9`: all five checks in the rubric pass (Frontend Build, Documentation Build,
  Backend Tests, API Types, PR conventions), and CodeQL. Docker Build was skipped (not required).

---

The first review follows as written. Its findings refer to `84b3af24b`.

## Summary

The PR stops YouTube API searches after a 429, skips a host after one DNS or connect failure, refuses search engines,
and tries guessed search URLs once and only when the homepage loaded. The search-engine and guessed-URL parts work, and
tests and CI are green. The dead-host registry isn't safe yet. One short DNS or VPN problem marks every host that was
in flight as dead until the process ends, because the route check it relies on doesn't test what it claims to. That
includes `www.googleapis.com` and shared vendor hosts such as `webapi.legistar.com`. When the YouTube API host is
marked, later places are searched as if they had no channel and stamped as checked for 60 days. That is blocking. The
429 stop also ignores the second API key and the daily quota reset; it should be fixed, but it follows the issue's
wording and loses nothing for good.

## Scope of Change
- Files changed: 10 (+530 / -90, including the automated review file this one replaces)
- Areas touched: packages (scrapers), web_docs, scripts (one import and its use removed)
- Commits:
  - 12667e907 fix(scrapers): channel discovery skips a spent YouTube quota, dead hosts and search engines (#3689)
  - 84b3af24b docs(pr-3691): auto-write rubric review [skip review]
- Range reviewed: `3c9e79abd..84b3af24b`

## CI Status

On `84b3af24b`, the head before this review was committed:

| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pass |
| API Types | pass |
| PR conventions | pass |
| CodeQL and Analyze (3) | pass |
| Docker Build Test | skipped (not required) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Test keys are dummies (`k0`).
- Fabricated data in a served path: clean. Nothing in `api/` or `web_app/` changed.
- Personal data, privacy and ethics: no personal data. Requests still identify as `open-navigator`, and no proxy or
  disguise was added. See the third 🟡 finding on 429 handling.
- Destructive or bulky data changes: clean.

## Strengths
- A 429 on `search.list` now counts as a skipped call, so `load_missing_county_channels.py:597` leaves the place
  unstamped instead of recording "no channel".
- The one home-line retry (#2555) still runs before a host is marked, and YouTube hosts never enter the registry.
- The DuckDuckGo lookup is removed, and the Google form on a town's homepage is dropped before any request.
- No guessed URLs on a site whose homepage failed, which removes most of the 3 to 5 minutes the issue measured.

## Findings

### 🔴 Blocking (Critical)

**1. A short DNS or VPN problem marks good hosts dead for the rest of the process, shared API hosts included.**
`packages/scrapers/src/scrapers/discovery/scrape_http.py:269-287` (marking), `:599-600` (skipping), `:213` (registry).

`mark_host_dead_if_route_up` treats a passing `require_vpn()` as proof that the failure was the host's fault. It isn't:

- *The check is cached.* Within 120 seconds of the last pass, and with the route table unchanged, `require_vpn()`
  returns without any network request (`youtube/vpn_guard.py:353-359`). The home-line retry uses the same resolver, so
  it fails the same way. Reproduced with fakes: the guard had just passed, 21 hosts failed once with
  `[Errno -3] Temporary failure in name resolution`, DNS came back, and all 21 raised `DeadHostSkipped`. The guard made
  0 IP lookups.
- *The check waits out a flap, then blames the host.* With the tunnel route missing, `require_vpn()` re-checks for up
  to 90 seconds and returns normally when the route is back. The host is then marked for a failure that happened while
  the route was down. Reproduced. `test_vpn_blip_does_not_mark_a_good_host_dead` misses this because its fake raises at
  once. The 13 December Discover log has 12 "VPN check passed again after a route blip" lines.

Nothing expires a mark, and only tests call `reset_dead_hosts()`. The registry is per process, and one Discover process
covers every state over days. Two concrete failures:

- *Discover.* `_youtube_api_get` calls `www.googleapis.com` through `async_get_with_vpn_bypass`, and that host is not a
  YouTube host to `is_youtube_url`. One failure marks it dead. Every later search raises `DeadHostSkipped`, which
  `_search_youtube_api` catches and returns as `[]`. `api_calls_skipped` stays 0 (reproduced), so
  `load_missing_county_channels.py:597-603` stamps each place without a channel as checked, and it isn't retried for
  60 days (`DEFAULT_RECHECK_AFTER_DAYS`). This is the "searched, found nothing" mistake #3563 set out to stop.
- *Platform readers.* `PoliteClient._raw_get` (`platforms/http.py:268`) uses the same function. All Legistar portals
  read `webapi.legistar.com` and all Vimeo portals read `vimeo.com`, so one failure there ends every remaining portal
  on that vendor for the run, recorded as `error`. Before this PR, one failed page was one failed page.

The Discover log has no connection failure to `googleapis.com`, so this is rare per request. The cost when it happens
is the rest of a multi-day run, with no loud log line.

Fix, all small:
- Never mark API or shared vendor hosts: at least `net.direct.is_excluded_host(url)`, plus the hosts in
  `platforms/http.py`. Better, make the registry opt-in, so only channel discovery's town-site fetches use it.
- Before marking, resolve and connect to a known-good host at that moment, not from the cached pass, and don't mark if
  the guard had to wait through a flap.
- Give a mark an expiry (for example 15 to 30 minutes), or require a second failure some minutes later.
- Don't simply exclude Errno -3: the log has 153 of them against 37 "Name or service not known", and many are for
  domains that stayed unresolvable, so it can't separate the two cases.
- Add tests for a cached pass, a flap that recovers, and `googleapis.com` failing once.

### 🟡 Should fix (Important, non-blocking)

**2. The 429 stop ignores the other API key and the daily reset.**
`packages/scrapers/src/scrapers/youtube/youtube_channel_discovery.py:1218-1220`, `:1206`, `:1241-1248`.
The 429 branch returns before the body is read, so it can't tell a spent daily quota from a short rate limit, doesn't
set the key aside and never tries the next one. Reproduced with two keys: a 429 on the first stops all searches while
the second was never called. The stop also never clears, though `YouTubeKeyPool` brings keys back at midnight Pacific.
In the log, Georgia's searches were refused from 18:49 on 14 December and worked again at 02:00:55 on 15 December,
55 seconds after the reset, in the same state run. API hits for 59 places followed by 04:42. With this PR that state
would have had none of them. The issue asks to stop "for the rest of the run", but also for "the same or more channels
found". The skipped places stay unstamped, so a later run retries them, which is why this isn't blocking.
Fix: on a 429, set that key aside and try the next key; when all are out, stop until `key_pool.reset_time()`. Give a
short rate limit one wait using `Retry-After`.

**3. `require_vpn()` runs on the event loop and can freeze a crawl for 90 seconds per failure.**
`scrape_http.py:281`, called from the coroutine at `:614`.
It uses blocking `time.sleep` and blocking IP lookups. With the VPN up and the last check recent, it costs nothing;
otherwise it makes two IP lookups at most every 2 minutes. With the VPN off, every DNS or connect failure waits the
full 90-second grace, holds up every concurrent request, and marks nothing, so the next failure waits again. Reproduced
with a 4-second grace: two requests to one dead host took 8.2 s, and the loop froze for 4.1 s. The platform and venue
readers don't need the VPN and never paid this before. The log shows the tunnel down for long stretches on 14 December.
Fix: run the check with `asyncio.to_thread` and with no flap wait, so a failed check returns at once.

**4. After a 403 or 429, the site-search loop keeps requesting the same host.**
`youtube_channel_discovery.py:959-961`. The blocked URL is remembered, but the loop goes on to the next one. Reproduced:
4 more requests after the first 429. The log shows it live on `www.casselberry.org` at 09:15:04 on 14 December. The
behaviour is older than this PR, but the PR rewrites this loop, and its new doc line says the opposite
(`web_docs/docs/data-sources/youtube-discovery.md:562`). `AGENTS.md` says a 403 or 429 means stop. The homepage and
follow-up page paths do stop. Fix: return when `_response_block` is set, and add a test.

### 🔵 Nits / suggestions (Minor)
- `scrape_http.py:240-257`: `is_search_engine_url` matches every Google host, so `sites.google.com`, `docs.google.com`,
  `drive.google.com` and `calendar.google.com` are refused as search engines in the browser fallback. Some small towns
  publish there. Match `google.<tld>`, `www.google.<tld>` and `cse.google.com`.
- `scrape_http.py:216-234`: the check walks the exception chain, so a VPN connect timeout followed by a home-line reset
  marks the host, though the docs say a reset doesn't. Read from the code, not run.
- A site's own `/search` that redirects to Google is still followed (`follow_redirects=True`). Not seen in the log.
- `website_youtube_search.py:1-10`: the module docstring still describes the DuckDuckGo API.
- `youtube-discovery.md:561`: "one VPN flap does not mark good hosts dead" is not true today (finding 1).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Refs #3689`; the PR lists the two unmet "Done when" lines (rate and finish estimate, GA rerun) |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | `scripts/` only loses a removed import and its use |
| dbt for transformations, naming, keys, years | n/a | No models |
| Scope label, match evidence | n/a | No UI |
| Docs | Partly | Right page updated; two statements are wrong (findings 1 and 4) |
| Telemetry and logging | Yes | loguru |
| Tests | Partly | 22 tests added; gaps below |
| Shared libraries | Yes | Package and related root tests run |
| Scraping (`AGENTS.md`) | Partly | Finding 4 |

## Test Coverage
- `packages/scrapers`: 961 passed, 2 skipped, with the worktree's code confirmed as the import.
- Six related root test files (site search, channel discovery, channel page, pattern gate, `scrape_http`): 56 passed,
  2 skipped. A wider run of every root test that imports `scrapers` was cut off by a time limit; CI's Backend Tests pass.
- `ruff check`, head against `origin/main`: `scrape_http.py` 24 against 22, the new test file 5,
  `website_youtube_search.py` 5 against 6, the rest unchanged. Seven new findings in all; CI doesn't fail on them.
- Not covered: the real `require_vpn` (cached pass, recovering flap), `googleapis.com` marked dead, two keys with a
  429, the quota reset, and a 429 partway through the site search.
- The reproductions used fake transports only. No discovery run, network crawl or warehouse write was made.

## Verdict

**request-changes** (first review; the current verdict is in the third review at the top). Fix finding 1 before merge. Finding 2 should go in the same PR, since it decides whether the next
Discover run finds as many channels as the last one. Findings 3 and 4 are small and touch the same lines.
