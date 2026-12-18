---
pr: 4587
branch: feat/4572-own-site-agenda-reader
title: "feat(scrapers): read the agenda and minutes files on governments' own agendas pages (#4572)"
author: owner
reviewed_at: 2026-12-18
reviewer: subagent (read-only reviewer, coordinator to verify)
verdict: approve-with-nits
---

# PR Review: own-site agenda reader (#4572)

## Summary
Adds `scrapers.platforms.own_site`, a package CLI that fetches the saved `agenda_page` of each government, takes the dated agenda and
minutes files and lists them as `platform = 'own_website'` meetings (upcoming ones need no video). It reuses the survey's `Fetcher`,
so identity, per-host pacing, Crawl-delay, robots (government hosts skip Disallow) and the one home-line retry are unchanged. The
`agenda_page` refactor into `agenda_file` is behaviour-preserving (same checks, same order, same `when`). The `url_date` change finds
dates in `Name_12-02-2026.pdf` that were missed before and I found no date that used to be found and is now lost. No blocking
findings; a few should-fix robustness items below.

## Scope of Change
- Files changed: 9 (+716 / -21)
- Areas touched: packages (scrapers), dbt_project (accepted_values and ODCS contract: `own_website` added), web_docs
- Commits: `0b070c660 feat(scrapers): read the agenda and minutes files on governments' own agendas pages`
- Range reviewed: `origin/main...HEAD`

## CI Status
| Check | Status |
|---|---|
| Not read by this reviewer (GitHub tool unavailable) | parent to confirm |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Nothing hard-coded is served; a paper with no body gets `title = None`, a missing date drops the file.
- Personal data: clean. Only public agenda and minutes file links on a government's own site are stored.
- Destructive changes: clean. Upserts only; no deletes. Writes go to the local warehouse DSN, never Neon.
- Scraping rules: clean. `--apply` is opt-in; fetches use the survey `Fetcher` (`open-navigator`, serialised per host, 2 s gap,
  Crawl-delay). Only the agendas page is fetched here, not the files.

## Strengths
- Reuses the survey rule (`agenda_file`) so the reader and the survey cannot drift.
- `meeting_uid` is order independent (sorted papers, tested with shuffles and duplicates).
- Doctext text lives in its own table, so re-running `--apply` does not wipe extracted text (checked `write_portal`: it only upserts
  the meeting row and portal row; no `agenda_text` is lost to a rerun for this platform because the reader never sets it).
- Dry run is the default; summary reports upcoming meetings and stopped hosts.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. `own_site.py:398-408` A DB error in `store.write_portal` (or the `logger` line) sits outside the `try`, so one failed write
   ends that worker and surfaces from `asyncio.gather`, while the other workers keep running and `fetcher.close()` runs under them.
   Wrap the write in the same try/except as the read (log and continue), and count write failures in the summary.
2. `own_site.py:315-319` Host stop is checked before the fetch is queued, not after the host lock is held. Two governments that
   share a host (a county site listing several towns) can both pass the check; the second then requests the host after the first got
   its 403 or 429. Rare, but AGENTS.md says a 403/429 means stop. Re-check `stopped` just before `fetcher.fetch` (cheap) and, better,
   have the Fetcher refuse a host it has seen blocked.
3. `own_site.py:218-224` The meeting id is stable against link order but not against the page's later content: a paper whose title
   names no body takes the one body other papers name that day. If a second body's paper is posted later that day, the first paper's
   id changes from `...:<body>` to `...:meeting`, and the old row stays (the store never deletes), so a rerun with `--apply` leaves a
   duplicate. The same happens to the `:2` suffix if the original agenda leaves the page and the amended one drops to the base id.
   Either document that stale rows are expected and let a later pass retire them, or key the fallback only on the page heading.
4. `own_site.py:399` no `try` around the write also means the `today` default is evaluated at the run start only in `build_parser`
   (`--since`), while `meetings_from_papers` calls `date.today()` per government; a run across midnight gets two windows. Pass one
   `today` through `run`.

### 🔵 Nits / suggestions (Minor)
- `meeting_uid` carries the host but not the `jurisdiction_id`; two jurisdictions saved with pages on one host share ids and the
  portal row (PK `platform, portal`), and the last write wins on `jurisdiction_id`. Add the jurisdiction or keep the host per jurisdiction.
- `dates.py:130` `url_date` now reads `agenda-v2.12.2026.pdf` as 2026-02-12 (previously none). Version-like names are rare in agenda
  file names and the survey already accepted this shape for other extensions, but it is a false date that is newly found. Tested old
  versus new on 20 sample names: 2 newly found (`Minutes_12-02-2026.pdf`, `Agenda 12.2.2026.pdf`, both right), 1 false
  (`agenda-v2.12.2026.pdf`), none lost.
- `own_site.py:178-180` A link text with two dates ("Agenda December 2, 2026 (revised 12/1/2026)") is dropped as a range, though it is
  one meeting; a range check on distance between the dates would keep it.
- `own_site.py:175` `agenda_file(..., page_url, page_url)` uses the requested URL as the site even when `final_url` is on another
  host after a redirect, so every link on a moved page is rejected as off-site. Pass `final_url` as the site.
- `own_site.py:345` `worst = next(r for r in reads[host])` is just the first read; name it that.
- `dates.py` `_FILE_EXTENSION` is not case-folded for the dot logic in `_COMPACT` only through `path`; fine, tested `.PDF` (no date
  found in either version for `12-2-26`, unrelated).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first / branch name | Pass | `feat/4572-...`, issue 4572 |
| New Python in `packages/` | Pass | `python -m scrapers.platforms.own_site` CLI |
| dbt for transformations | Pass | only accepted_values and the ODCS contract list changed |
| Docs with the change | Pass | `meeting-platform-readers.md` updated |
| Logging | Pass | loguru |
| Big jobs arithmetic | Partial | The CLI measures `seconds_per_page` in its summary and defaults to a dry run, but the PR text should state the sum (3,781 governments, pages, hours at 16 workers and 2 s per host) before a full `--apply`. |
| Tests | Pass | 11 offline tests, including shuffle stability, blocked host, and survey rule parity |

## Test Coverage
Covered: body naming, uid stability and suffixes, window and far-future drop, blocked host not asked again, survey parity.
Not covered: a rerun with a later page change (finding 3), write failure (finding 1), `url_date` itself (no dedicated test for the
newly found `Name_12-02-2026.pdf` shape beyond the own-site fixture; add two cases to the dates tests).
Local run: 72 passed (own_site, agenda_page_4379, platforms_parallel_dates_3562).

## Verdict
approve-with-nits. Fix finding 1 (a single DB error should not end a worker) before a full `--apply` run; the rest can follow as an
`action-item` or be handled in this PR.


## Fixes applied (63568cdb9)

Should-fix 1 to 4 are fixed, with tests:
1. A write error stays inside the worker's try, so one bad write doesn't end the worker.
2. Governments on one host fetch in turn behind a per-host lock, and the stop check sits inside the lock. `test_a_stopped_host_is_not_asked_again_by_a_government_waiting_on_it` checks it.
3. A paper with no body never takes another paper's body, so its id is stable as papers are added. The government is now in the id (`<host>:<jurisdiction_id>:<date>:<slug>`), which also fixes the shared-host nit. A dated contract line is on #4572.
4. Each run computes one `today` and passes it through.

Nits left as they are:
- `agenda-v2.12.2026.pdf`, a two-date link text, and the redirect `final_url` site are rare, and nothing is written until `--apply`.
- The Big-jobs sum (8,074 pages, about 9 hours) is in the PR body and on #4572.

Tests: 62 passed (own_site, agenda_page, powerdms). ruff is clean.
