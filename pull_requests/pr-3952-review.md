---
pr: 3952
branch: feat/2110-ballot-location-finder
title: "feat(ballot): find candidate ballot-measure pages from official sites"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: python-packages-specialist subagent and coordinator (cloud worker 7)
verdict: approve-with-nits
---

# PR Review: feat(ballot): find candidate ballot-measure pages from official sites

## Summary
Second slice of #2110: the finder's code (`ingestion.ballot_locations.find`), a best-first crawl from official seeds
that writes ranked candidate pages to the cache, and `PoliteFetcher`. No crawl was run; tests use fake fetchers and
`httpx.MockTransport`. The subagent found one blocking issue (automatic redirects could leave the official hosts) and
three should-fixes (unpaced robots.txt request and robots 403/429 read as allow-all; pacing keyed differently from the
block set; a robots Disallow blocked the whole host). All are fixed in the second commit with tests.
Verdict: approve-with-nits.

## Scope of Change
- Files changed: 4 (finder, its test, `ballot-measure-locations.md`, this review)
- Areas touched: packages / web_docs
- Range reviewed: `origin/main..feat/2110-ballot-location-finder`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets, fabricated data, personal data, destructive changes: clean. Test HTML is written for the test.
- Scraping (AGENTS.md): honest `open-navigator` user agent; one request at a time, at least 2 s apart per site (or the
  Crawl-delay); government robots Disallow not applied, Crawl-delay honoured; other hosts' robots obeyed per path;
  403/429 stops the site; no login or bot-check handling; redirects checked on every hop.

## Strengths
- The crawl never leaves the seed hosts; every pure part is testable without a network.

## Findings
### 🔴 Blocking (Critical)
- Fixed: `follow_redirects=True` could follow a 30x off the official hosts. Redirects are now followed by hand (at most
  5), each hop checked with `allowed()`, robots and pacing; a leaving hop returns `status=0` unrequested, and
  `find_candidates` also drops a page whose final URL isn't allowed
  (`test_polite_fetcher_names_us_and_never_follows_a_redirect_off_the_official_hosts`).
### 🟡 Should fix (Important, non-blocking)
- Fixed: the robots.txt request is paced and recorded; a 403/429 on it raises `HostBlocked`
  (`test_a_robots_403_blocks_the_host`).
- Fixed: pacing is keyed by site (`base_domain`), the same key as the block set.
- Fixed: a robots Disallow on a non-government host raises `Disallowed`, which skips that URL only
  (`test_a_disallowed_url_is_skipped_but_the_host_is_kept`).
### 🔵 Nits / suggestions (Minor)
- `_GOV_HOST` treats any `<xx>.us` second level as government (`foo.co.us`); seeds come from our own jurisdiction
  URLs, so the effect is limited to robots handling on those hosts.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| New Python in `packages/`, `python -m` CLI | Yes | |
| Scraping rules (AGENTS.md) | Yes | see scans |
| No crawl in a cloud session | Yes | code and fakes only |
| Docs with the change | Yes | |
| dbt hold rule | n/a | no dbt change |

## Test Coverage
17 finder tests plus the 9 matching tests. Not covered: a live site (the first run is on the owner's machine).

## Verdict
approve-with-nits. Merge once the required checks are green.
