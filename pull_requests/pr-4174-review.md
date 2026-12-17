---
pr: 4174
branch: feat/2110-ballot-location-watch
title: "feat(ingestion): recheck passing ballot locations for upcoming measures"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator (cloud worker 1) with a python-packages-specialist read-only reviewer
verdict: approve-with-nits
---

# PR Review: feat(ingestion): recheck passing ballot locations for upcoming measures

## Summary
Adds `python -m ingestion.ballot_locations.watch`, which refetches each ballot-measure location that passed the
known-answer bar and lists the upcoming measures it names, with the source link and passage. The reviewer found four
real defects in the first commit (prose read as labels, page dates read as election years, a non-403 fetch error
crashing the run, blocked sites asked again); all four are fixed in the second commit with tests, plus two nits.
No crawl runs in this PR. Verdict: approve-with-nits.

## Scope of Change
- `packages/ingestion/src/ingestion/ballot_locations/watch.py` (new), `packages/ingestion/tests/test_ballot_location_watch_2110.py` (new)
- `web_docs/docs/development/ballot-measure-locations.md`, "Watch for upcoming measures"

## CI Status
| Check | Status |
|---|---|
| Backend Tests | pending at review time; `pytest packages/ingestion/tests/test_ballot_location_*_2110.py` 62 passed locally |
| Frontend Build, Documentation Build, API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. Nothing is served yet; a measure is listed only with a real label, a real
  nearby election year and the passage it came from. Anything unsure is left out.
- Personal data: none read or stored (government pages only).
- Destructive data changes: none. A failed read never overwrites the earlier file.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking) — all fixed in this PR
- Prose ("this measure to fund", "the issue is", "Issue 2026") was read as a label. **Fixed:** a label is a number that
  isn't a year, or one or two capital letters as written.
- A page date ("© 2026", "Updated 2026") was read as an election year. **Fixed:** a year needs an election word or a
  month within 40 characters.
- A timeout, TLS or PDF error raised out of the run. **Fixed:** only that scope is skipped.
- After a 403/429 the run kept asking the same site for other scopes. **Fixed:** the site is skipped for the rest of
  the run (AGENTS.md Scraping).
### 🔵 Nits / suggestions (Minor)
- Fixed: a 200 page with no readable text keeps the earlier list; files are written atomically.
- The nearest-year rule is still a heuristic: a page listing a past measure with no year beside a future election
  heading can read as upcoming. "On the ballot" should show the passage so a reader sees the evidence.
- `referred question` maps to `question` here but not in `matching._label_key` (keys can differ for that type only).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `feat/2110-...`, `Refs #2110` |
| Conventional Commits | Pass | co-author trailer present |
| New Python in `packages/` | Pass | package CLI module, `python -m` |
| Scraping | Pass | same `PoliteFetcher`, one page per scope, stops on 403/429 |
| No fabricated data | Pass | nothing guessed |
| Docs | Pass | `ballot-measure-locations.md` |
| Tests | Pass | 13 tests, offline |
