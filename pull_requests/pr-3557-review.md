---
pr: 3557
branch: feat/3555-place-paper
title: "feat(editions): place paper on every place page, the launch version of the weekly edition"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: coordinator (no reviewer subagent available in this session)
verdict: approve-with-nits
---

# PR Review: feat(editions): place paper on every place page, the launch version of the weekly edition

## Summary
This PR adds the launch version of the weekly edition: a small newspaper-style box at the top of each place page. It
is built only from edition records, and a place with no meetings gets a plain empty state. It also makes the edition API
accept the census geoid that the Places list links with, and names the place even when it has no editions. In dbt, it
removes transcript passages (garbled caption text with residents' names) from the edition source, and deduplicates
"Coming up" and keeps only agenda titles there. Tests cover the new API behaviour and the four page states, and the
compiled dbt model runs against the local warehouse. Verdict: approve-with-nits. The stored edition tables still need a
hand drop and rebuild, which waits on the owner and is stated in the PR.

## Scope of Change
- Files changed: 8 (+595 / -36, excluding `api.types.ts` and the generated ODCS contract)
- Areas touched: api / web_app / web_docs / dbt_project
- Commits: ae6f7deb3 feat(editions): place paper on every place page, the launch version of the weekly edition
- Range reviewed: `cbb66b528..HEAD`

## CI Status
| Check | Status |
|---|---|
| Documentation Build | pass |
| Frontend Build, Backend Tests, API Types, PR conventions | running when this review was written; the merge waits on them |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The only hit is the word "token" in regenerated OpenAPI doc text.
- Fabricated data: clean. Every masthead, headline and line comes from an edition record. The fallback headline is
  the record's own `meeting_count`. The empty state has no numbers. Test fixtures stay in `*.test.tsx` and
  `tests/`.
- Personal data: improved. Topic and upcoming summaries (transcript passages with residents' full names) are no
  longer served, and a `weekly_edition_item.summary` test keeps them null.
- Destructive data changes: none in the code. Rebuilding the `full_refresh=false` tables needs a hand drop. It is
  listed under "Not in this PR" and waits on the owner.

## Strengths
- The empty state is honest ("No meetings recorded for [Place] yet.") and never shows a raw id or "this place".
- "Coming up" reads the newest edition and drops past items, so an old meeting week never shows stale agendas as
  upcoming.
- The geoid lookup handles the city / school-district geoid collision that exists in the data (`0404720`), and a
  test pins the order.
- The dedupe was checked on the local data: 1,241 upcoming items, with 0 summaries and 0 body names.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/PlacePaper.tsx:5`: the paper imports helpers from `pages/ThisWeek.tsx`, which puts the
  ThisWeek page module into the place page's bundle. The helpers could move to a small `lib/editionFormat.ts`. Verified
  by reading the import. Small cost; the task asked for these helpers to be reused.
- `PlacePaper.tsx` `paperHeadline`: in a county roll-up, `rank_in_section` 1 is the county's own first decision, not
  the most noteworthy across all its places (the item model orders roll-up lines by government first). Picking the
  highest score would need a score column on the line. Verified in `weekly_edition_item.sql` (`order by is_own desc,
  from_name, ...`).
- `api/routes/editions.py` `RESOLVE_ID_SQL` adds one query per request. It takes about 17 ms locally (`explain analyze`,
  geoid index used), and the response cache (#3540) absorbs repeats.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/3555-place-paper`; `Closes #3555`; four parts; follow-up #3558 filed for the place page's "0 meetings" count |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | See scan |
| New Python in `packages/` | n/a | No new Python module |
| dbt for transformations | Yes | Dedupe and title cleanup are in dbt |
| Naming | Yes | No new columns |
| Keys | Yes | PK/FKs unchanged; new data test on `weekly_edition_item.summary`; ODCS regenerated |
| Calendar years | n/a | |
| Scope label matches filter | Yes | The masthead names the place and the week shown |
| Match evidence on filtered tiles | n/a | No content filter |
| Docs | Yes | `weekly-edition-design.md` "Pages" and the launch cleanup |
| Telemetry and logging | Yes | Existing spans; the resolved id is set on the span |
| Tests | Yes | API: geoid on both routes, name on an empty place, lookup order. UI: full week, quiet week, no editions, county |
| Shared libraries | n/a | No `packages/` change (the ODCS contract was regenerated with the datamodels tests run: 38 passed) |

## Test Coverage
Run locally:
- `pytest tests/test_api_editions.py`: 16 passed.
- `pytest packages/datamodels/tests/test_odcs.py test_odps.py`: 38 passed.
- `ruff check` on the changed Python: clean.
- `vitest`: the full suite was run once, then the fixed `noAllCaps` test and `PlacePaper.test.tsx` were re-run (8 passed).
- `tsc --noEmit`: clean. `npm run build`: OK.
- The compiled `int_weekly_edition__source` was run read-only on the local warehouse.

`dbt ls --select int_weekly_edition__source+` downstream is `int_weekly_edition__spine`, `weekly_edition` and
`weekly_edition_item`; the rebuild uses those named models. The dbt tests on the stored edition tables pass only after
they are dropped and rebuilt.

## Verdict
approve-with-nits. Merge when the required checks are green.
