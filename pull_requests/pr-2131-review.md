---
pr: 2131
branch: feat/2105-statewide-ballot-results
title: "feat(dbt): statewide ballot results and topic links from the NCSL file"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: coordinator (diff read; the dbt build and tests were run by the data-dbt-specialist subagent)
verdict: approve-with-nits
---

# PR Review: statewide ballot results and topic links from the NCSL file

## Summary
Fixes the null `state_code` in NCSL staging and adds two served marts: `ballot_measure_result` (one row per statewide
measure per election) and `ballot_measure_topic_link` (curated keyword links with the matched term). Keys and FKs are
declared with enforced contracts, years are integers, the ODCS contracts are regenerated, and a doc page is added. The
dbt tests passed (28/28, then 23/23). Approve with one nit on `is_upcoming`.

## Scope of Change
- Files changed: 12 (+609 / -8)
- Areas: dbt_project, web_docs
- Commit: 7c655f16 feat(dbt): statewide ballot_measure_result and ballot_measure_topic_link marts (#2105)

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at writing |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean; every value traces to the NCSL export, and `source_url` is left null, not
  invented. Personal data: none; ballot measures are public records. Destructive: none; new tables only, and the older
  ballot marts are untouched.

## Strengths
- The general-election date formula was checked by hand for all seven weekday cases of November 1.
- American Samoa is dropped explicitly for the FK, not silently.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `ballot_measure_result.sql`: `is_upcoming = not (any_pass or any_fail)` is true for the 2026 measures, although those
  elections were held on 2026-11-03. The snapshot predates the results. The API/UI layer of #2105 must treat
  "no result and election_date < today" as "result not loaded yet", never as "On the ballot". Better still, re-download
  the NCSL file first. Not changed here, to avoid a table swap under the new FK.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `feat/2105-…`, Refs #2105 (the issue stays open for the API and UI) |
| Conventional Commits | yes | |
| dbt for transformations | yes | |
| Naming | yes | state_code + state; no dim_/fact_ |
| Keys | yes | PKs and FKs as enforced contracts |
| Calendar years | yes | integer election_year |
| Docs | yes | ballot-measures-data.md |
| Tests | yes | dbt not_null/unique/relationships |

## Test Coverage
- dbt build by name: 28/28 and 23/23 passed (subagent run against localhost:5433).

## Verdict
approve-with-nits. Merge when the required checks are green.
