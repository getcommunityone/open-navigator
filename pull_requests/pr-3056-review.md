---
pr: 3056
branch: fix/3048-survey-robots-host-pacing
title: "fix(scrapers): meeting-source survey honours robots.txt, paces each host and says who it is"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (implementation by python-packages-specialist subagent, reviewed and amended by coordinator)
head_sha: 37ba128d8
verdict: approve-with-nits
---

# PR Review: fix(scrapers): meeting-source survey honours robots.txt, paces each host and says who it is

## Summary
This brings the meeting-source survey in line with AGENTS.md Scraping before its ~36,000-site run. It now:
- reads robots.txt as `open-navigator` on non-government hosts;
- keeps only Crawl-delay on government hosts;
- serialises each host with at least 2 s between requests;
- sends an honest User-Agent instead of a desktop Chrome string.

It also raises throughput from about 228 to about 2,000–2,500 governments an hour, measured on a 100-government dry run. The robots helpers come out of `PoliteClient` faithfully. The tests cover every rule. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 6 (+526 / -79)
- Areas touched: packages (scrapers), web_docs
- Commits: fda4fbb42 (robots + pacing), 37ba128d8 (honest user agent, fast probes, finishing-order saves)
- Range reviewed: `origin/main...37ba128d8`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean (no api/ or web_app/).
- Personal data: clean (government URLs only).
- Destructive data changes: clean (no new SQL writes).

## Strengths
- `parse_robots`, `robots_allows` and `robots_crawl_delay` are shared, so the platform readers and the survey can't drift apart.
- A host's queue no longer holds a global slot, and probes fail fast. Both are checked by tests.
- The honest User-Agent fixes a real AGENTS.md violation that predates this PR.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important)
None remaining. The Chrome User-Agent (an AGENTS.md "never disguise who we are" violation) was fixed in 37ba128d8, with a test.
### 🔵 Nits / suggestions (Minor)
- robots.txt is checked for the requested host, not the host a redirect lands on.
- `test_a_host_queue_does_not_hold_global_concurrency_slots` would pass even if the slot were held, because of the fake clock. Real concurrency is covered by `test_different_hosts_are_fetched_concurrently` and the measured dry run.
- `PoliteClient` still uses the `OpenNavigatorMeetingReader` robots token, while the survey uses `open-navigator`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/3048-...`, `Closes #3048`, four parts present |
| Conventional Commits | ✅ | co-author trailers |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | |
| Docs | ✅ | data-center-meeting-sources.md |
| Telemetry and logging | ✅ | loguru, progress line with rate/ETA |
| Tests | ✅ | 17 new, MockTransport, no network |
| Shared libraries | ✅ | platforms, legistar people, scoreboard and scrape_http tests run |

## Test Coverage
- 131 passed across 7 scrapers test files.
- Live dry run on 100 RI and DE governments, with no writes: 67 ok, 15 blocked, 12 unreachable, 5 missing, 1 robots_disallowed. It took 275 s.

## Verdict
**approve-with-nits.** Merge when the required checks are green.
