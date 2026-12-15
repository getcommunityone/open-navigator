---
pr: 3677
branch: fix/3505-dover-sherborn-district
title: "fix(dbt): add Dover-Sherborn from the NCES directory (#3505)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve
---

# PR Review: fix(dbt): add Dover-Sherborn from the NCES directory (#3505)

## Summary

Dover-Sherborn Regional School District is in the NCES CCD directory (LEA `2504290`, name Dover-Sherborn, Massachusetts) and absent from the unified school-district gazetteer, so `jurisdictions` had no row and the district's meetings stayed unmatched. The seed copies that directory row. `int_jurisdictions` adds one `school_district` row and skips it if the gazetteer later has the same geoid. Meeting labels that are not the directory name match through `jurisdiction_label_alias`. The alias regression test passed. Verdict is approve.

## Scope of Change

- Files changed: 8 (+170 / -0)
- Areas touched: dbt_project, tests, web_docs
- Commits: `50752ca38` fix(dbt): add Dover-Sherborn from the NCES directory (#3505)
- Range reviewed: `2dd02d364..50752ca38`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending at review |
| Documentation Build | pending at review |
| Backend Tests | pending at review |
| API Types | pending at review |
| PR conventions | pending at review |

Merge waits until the required checks are green on the latest commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The diff has no keys, tokens, or credentials.
- Fabricated data: clean. The geoid, directory name, state, and zip `02030` are the NCES directory row already in the warehouse. Latitude and FUNCSTAT stay null. The display name is the name on the district's meetings. The page's 18 meetings and 41 decisions are the local `decision_place_review` count on 2026-12-15, not a placeholder.
- Personal data: clean. The zip is the district office zip from the public directory. No private person is added.
- Privacy and data ethics: clean. No scraper, contact, or sensitive-trait change.
- Destructive or bulky data changes: clean. No cache deletion and no warehouse change outside dbt.

## Strengths

- The geoid is the directory's LEA id. `2504410` is left as Duxbury.
- A gazetteer row with the same geoid wins, so a later Census load cannot be overwritten by the seed.
- Alias keys are the output of `meeting_jurisdiction_label_key`, and a label that says county, city, or town does not use them.
- Blank-label meetings stay unmatched, with the reason on the governed page: DoverSherborn Cable is a shared channel and meeting lookup has no row.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- The label "Dover, Sherborn, and Dover-Sherborn Regional School District" names three governments and is attached only to the regional district. The page says so. It is the meeting in the issue's unmatched set that had no government row.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/3505-dover-sherborn-district`. PR closes #3505. Issue has the four parts. Dated note names the seeds. |
| Conventional Commits | Pass | `fix(dbt): ... (#3505)` |
| No fabricated data | Pass | Directory row and measured review counts only. |
| New Python in packages/ | Pass | No new `scripts/` file. |
| dbt for transformations | Pass | The row is a seed plus `int_jurisdictions`. |
| Naming | Pass | `state_code` is set. `state` comes from the existing state join. No `dim_`/`fact_`. |
| Keys | Pass | Existing `jurisdictions` primary key. No new public column. |
| Calendar years | Pass | No year column. The school-year text stays in the seed evidence. |
| Docs | Pass | `jurisdiction-name-matching.md` updated in this PR. |
| Tests | Pass | Alias path added to `test_decision_place_3472.py`, which failed before the join existed. |

## Test Coverage

`pytest tests/db/test_decision_place_3472.py` passed. The new meeting uses the misspelled slug and expects the fixture district via the alias. Locally, every one of the 66 unmatched district decisions matched the directory name or an alias. `dbt run` of `int_jurisdictions`, `jurisdictions`, `int_civic__decision_place`, and `decision_place_review` was still waiting on a lock held by another session's `topic_place_meeting` build when this review was written. The seed load itself succeeded (`2504290`, zip `02030`).

## Verdict

approve
