---
pr: 3672
branch: fix/3452-gsa-mailing-city
title: "fix(dbt): stop serving a neighbour's website from a GSA mailing city"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator, refining the github-actions stub
verdict: approve-with-nits
---

# PR Review: fix(dbt): stop serving a neighbour's website from a GSA mailing city

## Summary

GSA `.gov` rows were attached to a place by the registrant's mailing city, and `gsa` outranks the directory and Wikipedia rows, so North Little Rock was served `lakevillagear.gov`. The match now requires the organization or agency to be that government, or the domain to contain a word of the place's name. A governing-body role after the name ("Jefferson County Commission") still matches, so Jefferson County, WV keeps `jeffcowv.gov`. The local rebuild serves North Little Rock `http://nlr.ar.gov`, and `assert_gsa_mailing_city_not_served` passed. Verdict is approve-with-nits: the role-word list is copied three times, and that is the only finding.

## Scope of Change

- Files changed: 3 (+167 / -19)
- Areas touched: dbt_project, web_docs
- Commits:
  - `ddf4811d9` fix(dbt): stop serving a neighbour's website from a GSA mailing city
  - `20257d6a6` merge origin/main into fix/3452-gsa-mailing-city
- Range reviewed: `456b031e6..20257d6a6` (the code change). A later commit only refines this review.

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pending at review time |

Merge waits until the four required checks are green on the branch head.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The diff has no keys, tokens, or passwords. The pre-commit secret scan passed.
- Fabricated data: clean. No served dollar amounts or invented counts. The test names real jurisdiction ids and the domains from the issue.
- Personal data: clean. Registry organization and agency strings stay in the intermediate model as the source gives them. No private person is added.
- Destructive data changes: clean. No cache deletion, no bulk file, no warehouse change outside dbt. The local rebuild replaces `intermediate.int_jurisdiction_websites` and `gold.jurisdictions` through dbt, which is the model's normal build.

## Strengths

- The cause in the issue comment is the change that landed: mailing city is not treated as the government's name.
- Jefferson County, WV still resolves to `https://jeffcowv.gov` because "County Commission" is a governing body, while Des Moines is no longer given `ciww.gov`.
- The regression test checks both the GSA attachment and the served `website_url`, and it passed on the rebuilt local warehouse (0.83s).
- The matching page states the rule in the same words as the SQL.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `dbt_project/models/intermediate/int_jurisdiction_websites.sql:179`, and the same list again at lines 283 and 292. The governing-body role words are copied three times. Verified by search. A later edit can update one copy and miss the others. A single `VALUES` list, referenced from the rank and both `IN` checks, would keep them together. Not required for this merge: the three copies match, and the Jefferson County and Des Moines cases were checked on the rebuilt table.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/3452-gsa-mailing-city`. PR says `Closes #3452`. The issue has Problem, Done when, Contract, and Read first. Follow-up #3656 is the Delevan league and Wikipedia URL, which this PR does not claim to fix. |
| Conventional Commits | Pass | `fix(dbt): stop serving a neighbour's website from a GSA mailing city` |
| No fabricated data | Pass | Scan above. |
| New Python in `packages/` | Pass | No Python added. |
| dbt for transformations | Pass | The match change is in the dbt model. |
| Naming | Pass | `website_url` unchanged. No dim/fact names. |
| Keys | Pass | No new public columns. Grain of `jurisdictions` is unchanged. |
| Calendar years | Pass | No year column. |
| Scope label matches filter | Pass | No UI filter. |
| Match evidence on filtered tiles | Pass | No tile. |
| Docs | Pass | `web_docs/docs/data-sources/jurisdiction-website-matching.md` already has frontmatter. The new section is the rule. |
| Telemetry and logging | Pass | No new service. |
| Tests | Pass | `assert_gsa_mailing_city_not_served` fails if a named neighbour domain is still attached or served, and if North Little Rock or Jefferson County, WV loses its own site. |
| Shared libraries | Pass | No package library change. |

## Test Coverage

`dbt test --select assert_gsa_mailing_city_not_served` passed after `dbt run --select int_jurisdiction_websites jurisdictions` on the local warehouse. Served URLs were read back for the eight places named in the issue plus Jefferson County, WV. `dbt ls --select int_jurisdiction_websites+` shows about 220 downstream models; only the two selected models were rebuilt. The post-run foreign-key hook waited on a lock held by another session's `topic_place_meeting` build and was cancelled. That hook does not change `website_url`.

Delevan, NY still serves `https://www.yorkshireny.org` from the league directory and Wikipedia. The test checks only that the GSA row is gone, and #3656 tracks the rest.

## Verdict

approve-with-nits. Nothing blocking. The duplicated role list can wait. Merge only after the required CI checks are green on the branch head.
