---
pr: 4438
branch: feat/4433-municode-meetings
title: "feat(scrapers): find every Municode Meetings portal and log its meetings from agendas and minutes"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: python-packages-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(scrapers): find every Municode Meetings portal and log its meetings from agendas and minutes

## Summary

The PR adds a Municode Meetings portal reader that pages through a portal's whole meeting table. Each meeting gets
its agenda, packet and minutes PDFs, whether or not it has a video. It adds a sweep that guesses each government's
portal address and checks each guess first by a TLS handshake, then by the page. It puts `municodemeetings.com` on the
public meeting host list and keeps the sweep's rows when the survey runs again. The reviewer found three Important
issues, all fixed and tested in 7a29c6093: a plain-name guess could give one portal to two governments, a network
failure was recorded as "no portal", and a dry run marked places as checked. CodeQL flagged two substring host checks
in the tests; they now compare parsed host names. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 8 (+1,406 / -6, excluding this review), including a 60 KB trimmed HTML fixture
- Areas touched: packages (scrapers), web_docs
- Commits:
  - ca06ff00a feat(scrapers): find every Municode Meetings portal and log its meetings from agendas and minutes (#4433)
  - 5b459e9be fix(scrapers): judge a Municode portal by its address, not its client code; try town and city endings (#4433)
  - bcdd4c9cd fix(scrapers): Municode sweep reads Census names like 'Indianapolis city (balance)'; docs: Tennessee run (#4433)
  - 7a29c6093 fix(scrapers): Municode sweep, review of #4438: a plain-name portal needs a fitting code and no rival; no answer is not 'no portal'; dry runs record nothing; pages counted by rows
  - plus the CodeQL test fix and this review
- Range reviewed: `origin/main...feat/4433-municode-meetings`

## CI Status

| Check | Status |
|---|---|
| Documentation Build | pass (bcdd4c9cd) |
| PR conventions | pass |
| CodeQL | fail on bcdd4c9cd: 2 "incomplete URL substring sanitization" alerts in the test file, fixed in this commit |
| Frontend Build, API Types, Backend Tests | pending at the time of writing; re-read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. No keys, tokens or credentialed URLs.
- **Fabricated data in a served path:** clean. No served path is touched. The reader keeps a field `None` when the row
  doesn't carry it (`body_name`, `video_url`).
- **Personal data and privacy:** clean. The pages are public meeting records of governments. The reader identifies as
  `open-navigator` through `PoliteClient`, honours robots.txt and the Crawl-delay, and stops on a 403, 429 or bot
  check. It never reads `meetings.municode.com`, which is bot-checked.
- **Nonprofit and neutral:** clean. No page copy.
- **Destructive or bulky data changes:** the survey's existing `DELETE` now deletes less (it keeps
  `found_on = 'municode_sweep'` rows). The sweep only inserts or updates. One 60 KB HTML fixture, trimmed to the
  meeting table: acceptable.

## Strengths

- The address-first identity rule was checked against all 77 Municode rows already held: 73 of the 75 guessed are
  accepted, one goes to the report (Calumet City), and one retired portal is turned down (Urbana).
- The arithmetic is written down before the big run (35,443 places, 108,482 guesses, about 17 hours), and the order is
  best first.
- `meeting_uid` keeps the old link reader's scheme, so re-reads update rows rather than duplicate them. On Tennessee,
  re-reading Jefferson City kept its rows.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

All three were fixed in 7a29c6093, each with a test:

1. `municode_sweep.py` `guesses`/`judge`: the plain-name guess (`calumet-il` for Calumet City) was an "exact" guess,
   so it skipped the client-code check and the rival lookup. Reproduced by the reviewer: Calumet City and a town
   called Calumet both judged `found`. Now it is judged as a first word. Test:
   `test_a_plain_name_portal_never_goes_to_two_places`.
2. `municode_sweep.py` `sweep`: a dry run appended to `checked.jsonl`, so a later `--apply` skipped those places.
   Now only `--apply` runs record places.
3. `municode_sweep.py` `handshake`/`check_place`: a timeout or reset counted as "no portal" and was recorded as
   checked. Now only a certificate refusal means no portal. No answer is an `error` that isn't recorded, and 10 in a
   row stop the sweep. Tests: `test_no_answer_is_an_error_not_a_miss`, `test_handshake_turned_down_is_a_miss`.

The first national run started before these fixes. It was stopped by its pid after 669 places. Its progress file was
set aside as `checked-run1-before-review.jsonl`, and the sweep restarted on the fixed code. That run found only the
two Tennessee portals, both correct.

### 🔵 Nits / suggestions (Minor)

- `municode.py` `read_meetings`: the short-page stop counted kept meetings, not table rows. Fixed with
  `table_rows()`, tested.
- `municode.py`: a row with no page of its own is keyed by its first file. If it gains a page later, its id changes.
  This is rare, and the docstring now says so.
- `municode_sweep.py` `cache_dir()`: from a worktree it points at that worktree's `data/cache`. This matches
  `parcels/coverage.py` and `venues/registry.py`. Runs pass `--out-dir` explicitly.
- `write_found` now rolls back on an error. The `media` value is `documents` (the dead `both` branch was removed).

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | #4433 with the four parts, Story SRC-3.1, Jira SCRUM-2696; follow-up #4439 (Madison AL/MO) |
| Conventional Commits | yes | co-author trailer on each |
| No fabricated data | yes | |
| New Python in `packages/` | yes | `python -m scrapers.discovery.municode_sweep`; nothing in `scripts/` |
| dbt for transformations | yes | ingestion only; bronze tables via the existing store |
| Naming | yes | `state_code` carried; no `dim_`/`fact_` |
| Keys | n/a | no new tables |
| Calendar years | n/a | |
| Docs | yes | `web_docs/docs/development/meeting-platform-readers.md`, "Municode Meetings (#4433)" |
| Telemetry and logging | yes | loguru |
| Tests | yes | 18 tests on a saved Kingsport page and the judge rules |
| Shared libraries | yes | 355 platform, survey and portal tests in `packages/scrapers` passed |

## Test Coverage

- Local: `packages/scrapers/tests/test_municode_meetings_4433.py`, 18 passed. `pytest packages/scrapers/tests -k
  "platform or survey or portal or municode"`, 355 passed. `ruff check` is clean on the new files; the 40 findings
  in `public_portals.py` were there before this PR.
- Live (local warehouse): the Tennessee sweep checked 405 places and found Kingsport and Bedford County. The portal
  read loaded 557 meetings since 2023; Kingsport has 310, 302 of them with an agenda and 175 with minutes.
- Not covered by a test: `sweep()`'s database writes (they need a warehouse). Exercised by the Tennessee run.

## Verdict

approve-with-nits. Merge once the required checks are green on the head commit.
