---
pr: 3691
branch: fix/3689-discover-speed
title: "fix(scrapers): channel discovery skips a spent YouTube quota, dead hosts and search engines (#3689)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: agent review (Claude Opus 5.5, did not write the code); replaces the automated github-actions scan
head_sha: 84b3af24be955b64fa81344216e67cdce4577327
verdict: request-changes
---

# PR Review: fix(scrapers): channel discovery skips a spent YouTube quota, dead hosts and search engines (#3689)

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

**request-changes.** Fix finding 1 before merge. Finding 2 should go in the same PR, since it decides whether the next
Discover run finds as many channels as the last one. Findings 3 and 4 are small and touch the same lines.
