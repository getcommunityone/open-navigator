---
pr: 3568
branch: perf/3562-parallel-portals-and-dates
title: "perf(scrapers): read 16 meeting portals at once and date the meetings saved with none (#3562)"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: coordinator (agent session; no reviewer subagent available in this run), on top of the github-actions heuristic pass
verdict: approve-with-nits
---

# PR Review: perf(scrapers): read 16 meeting portals at once and date the meetings saved with none (#3562)

## Summary
The portal reader (`scrapers.platforms.run`) now reads up to `--concurrency` hosts at once (default 16). Each host's
portals are read one after another, and `PoliteClient`'s per-host lock keeps every host at one request at a time.
`webapi.legistar.com` (every Legistar client) and `vimeo.com` and its subdomains (every Vimeo portal) each count as
one host. After a 403, a 429 or a bot check, `PoliteClient` sends nothing more to that host for the rest of the run.
The new `scrapers.platforms.dates` module dates Granicus rows and RSS items, and the links of the listing vendors
(Municode Meetings, IQM2, CivicWeb, eScribe and the rest), from fields the readers already fetch. The tests show no
host ever gets two requests side by side, a 429 stops the shared Legistar host with nothing more sent, and the
date forms that used to save as "no date" now parse. Verdict: approve-with-nits. Nothing blocks. The nits are
below.

## Scope of Change
- Files changed: 15 (+941 / -27, about 65 of the added lines are the bot's earlier review file, now replaced)
- Areas touched: packages (scrapers), web_docs
- Commits:
  - b824861ca perf(scrapers): read 16 meeting portals at once and date the meetings saved with none (#3562)
  - bb17b4bc6 docs(pr-3568): auto-write rubric review [skip review]
  - 6c4922e57 fix(scrapers): one result per target even when a target repeats; a long block is not a meeting row (#3562)
- Range reviewed: `cbb66b528..6c4922e57`

## CI Status
| Check | Status |
|---|---|
| Backend Tests (Python) | pending at the time of writing; merge waits for green |
| Documentation Build (Docusaurus) | pending; merge waits for green |
| Frontend Build (TypeScript + Vite) | pending (no frontend change) |
| API Types | pending (no API change) |
| PR conventions (linked issue) | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. A grep of the added lines for key, token, password and DSN patterns found nothing.
- Fabricated data in a served path: clean. Nothing in `api/` or `web_app/` changed. The fixtures are test files only,
  hand-built in each vendor's page structure and labelled as hand-built.
- Personal data: clean. No personal data is read, stored or logged.
- Privacy and data ethics (scraping): clean, and stricter than before.
  - The user agent is unchanged. One request at a time per host still holds and is now tested under concurrency.
  - A 403, 429 or bot check now stops the whole host for the run instead of one portal.
  - No retry was added. The one home-line retry for a 403 (#3394) is unchanged.
  - Only government meeting archives on the vendors named in `AGENTS.md` are read.
- Destructive or bulky data changes: none. No table or column changed, and `data/cache/` isn't touched.

## Strengths
- Grouping by host plus the existing lock makes "one request per host" hold by construction. The test checks it with
  a recording mock transport. A hand-run negative check (grouping and lock removed) showed the test catches 4
  overlapping Legistar requests.
- The stop-on-block is enforced in `PoliteClient.get`, so every reader gets it, Granicus caption loops included,
  with no per-reader code.
- Date search is conservative.
  - A year before 1990 or more than two years ahead is refused.
  - Ids in a query string never count.
  - A row climb stops at list containers, at blocks over 1,500 characters, and at any block naming two dates.
  - A row with no date stays `None` and is never guessed (fixture row `clip_id=5107`).
- Results keep target order, and `--concurrency 1` keeps the old behaviour.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `run.py` `group_by_host` and `read_targets`: `read_targets` builds its own index-based groups, so it doesn't call
  `group_by_host`, which stays in the contract and the tests. The two use the same `target_host` key and can't
  drift on grouping, but one helper would be tidier. Verified by reading both.
- The fixed date counts are not measured. The fixtures are hand-built (Granicus robots.txt admits only named
  search engines, and the task allowed no live fetch), and the warehouse wasn't queried in this session. How many of
  the 3,961 Granicus and 1,137 Municode rows gain a date shows only after the next portal run:
  `select platform, count(*) filter (where meeting_date is null) from bronze.bronze_platform_meeting group by 1`.
- The Legistar group is still read one client at a time on `webapi.legistar.com`, so it sets the floor on run time.
  This is documented in `meeting-platform-readers.md`, and it is the intended trade.
- A listing row that names two dates (for example "posted 12/01" next to the meeting date) gets no date. This is
  deliberate: no date beats a wrong one.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `perf/3562-...`; `Closes #3562`; issue has the four parts; filed in Jira (SCRUM-2347, triage story) |
| Conventional Commits | Yes | All three commits; co-author trailer on the agent commits |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | `scrapers.platforms.dates`; CLI flag on the existing `python -m scrapers.platforms.run` |
| dbt for transformations | n/a | Ingestion only |
| Naming / Keys / Calendar years | n/a | No model or table change; `meeting_date` stays a `date` |
| Docs | Yes | `web_docs/docs/development/meeting-platform-readers.md` has two new sections |
| Telemetry and logging | Yes | loguru: a progress line per portal and a warning when a host is stopped |
| Tests | Yes | 45 new tests that would have failed before (dates, parallel overlap, stop-on-block) |
| Shared libraries | Yes | `pytest packages/scrapers/tests`: 885 passed, 2 skipped. No other package or `api/` imports `scrapers.platforms` |

## Test Coverage
- Tested:
  - the date forms, with positive and refusal cases; `url_date`;
  - Granicus rows from cells, the row, a `<th>` and a file name; Granicus RSS from an ISO pubDate and the title;
  - CivicWeb day-first titles, Municode rows and URLs, IQM2 sibling divs and eScribe rows;
  - no bleed between two meetings in one block, and none from a long block;
  - per-host overlap under `--concurrency 16`, the concurrency cap, and `--concurrency 1` order;
  - a 429 stopping the shared Legistar host while other hosts carry on; a 403 stopping one host only; Vimeo
    subdomains sharing one lock; a repeated target.
- Not tested: a live portal, by design (no web requests in this task).
- Run locally: `pytest packages/scrapers/tests` (885 passed, 2 skipped), and `ruff check --isolated --select E,F,W`
  on the changed files (nothing new; the long lines already in `run.py` are unchanged).

## Verdict
approve-with-nits. Merge when the required checks are green. The nits need no change before merge.
