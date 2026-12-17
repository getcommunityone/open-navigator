---
pr: 4390
branch: feat/4226-money-and-talk
title: "feat(places): money and talk on a town's Government tab, from its own budget and decisions (#4226)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator
head_sha: 914bf3d52b5b1b4405599abea00dd6858aef1f71
verdict: approve-with-nits
---

# PR Review: feat(places): money and talk on a town's Government tab, from its own budget and decisions (#4226)

## Summary
Adds `place_money_and_talk` (dbt seed and mart), `GET /api/money-and-talk/place`, a Money and talk chart on a town's Government tab, and a redirect from `/money-and-talk` to that tab.

## Scans
- Secrets: none in the diff.
- Fabricated data: none. Both sides come from the warehouse: the Census budget and the decisions read from meetings. With either missing, the API answers `available: false` and nothing is drawn. Test figures stay in tests.
- Personal data: none. The mart holds government-level counts and dollars only.
- Destructive data changes: none. A new table and a seed; no existing table is changed or dropped. `dbt_project.yml` adds the new mart to `protected_after_drop`.

## Findings
- 🟢 Nit: the decision shares add up to less than 100 because subjects with no budget line count in the total. The caption says so.
- 🟢 Nit: the budget is one fiscal year (mostly 2023), while the decisions run from 2020 to now. The caption names both.
- 🟢 Nit: the old `/money-and-talk` page also had state and national views, a trend and a race. These are gone with the page; the API that fed them stays for the home page.

## Test Coverage
- API: available with categories and the month span; not available with no rows; a failed read is not available, not an error; bad, blank and missing ids are 422.
- Front end: the takeaway title in both forms (same subject, different subjects); the chart draws both shares, the key, the fiscal year and the span; nothing drawn without data.
- dbt: the seed's tests (unique, not null, each theme in `policy_theme_cofog`, each category accepted); the mart's PK, not-null and FK tests.
- Checked in a browser at Tuscaloosa, through the old address.

## Scope of Change

- 24 files changed, 869 insertions(+), 580 deletions(-)
- Areas touched: api, dbt_project, tests, web_app, web_docs
- Range reviewed: `origin/main...914bf3d52`

## CI Status

The required checks must be green on the final commit before merge.

## Verdict

approve-with-nits. Merge when the required checks are green.
