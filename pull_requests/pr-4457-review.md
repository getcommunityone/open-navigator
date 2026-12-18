---
pr: 4457
branch: cursor/fix-4217-money-moves-spending-c8ad
title: "fix(api): Money Moves counts only approved public spending (#4217)"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: the authoring agent (no separate reviewer; replaces github-actions heuristic #648)
head_sha: d7e5f8896481efff607e3d6e9ba6f2be48e79ac6
verdict: approve-with-nits
---

# PR Review: fix(api): Money Moves counts only approved public spending (#4217)

## Summary

The Public spending lens now keeps only approved public money: non-approval outcomes
and private developer costs are dropped, same-`subject_key` decisions count once, and
town pages offer the lens again. Response shape is unchanged. Nothing blocking was found.
The author wrote this review, so it isn't an independent read. It replaces the auto
heuristic review that landed first.

## Scope of Change

- Files changed: 6 (including this review)
- Areas touched: api / web_app / web_docs / tests
- Commits:
  - `d7e5f8896` fix(api): count only approved public money in Money Moves (#4217)
- Range reviewed: `origin/main..d7e5f8896`

## CI Status

Subscribed to the head branch. Required checks (Frontend Build, Documentation Build,
Backend Tests, API Types) and PR conventions must be green before merge. PR conventions
for `cursor/<type>-<issue>-<slug>-c8ad` depend on #4453 landing first.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** none in the diff.
- **Fabricated data in a served path:** none. Dollar figures in
  `tests/test_api_money_flow_spending_4217.py` are filter fixtures only; product paths still
  format warehouse amounts via `money_fmt`.
- **Personal data / privacy:** none.
- **Nonprofit and neutral:** n/a (no candidate / ballot / worship / give copy).
- **Destructive or bulky data changes:** none.

## Findings

### 🟡 Should fix

None that block merge.

### 🔵 Nits

1. **Conservative public-money EXISTS.** Decisions whose only linked `amount_type` is
   `Other` (or empty) are left out even when the outcome is an approval of a public
   contract. That prefers under-counting over claiming private developer costs as public
   spending. A follow-up could promote a dbt `is_public_spend` signal with `org_role`.
2. **Search-path contracts** still fold into the lens when `q` is set, without the new
   outcome/public filters (contracts have no outcome). Same as before; out of #4217's
   Done when, but worth a note if search totals look large.
3. **No live Tuscaloosa check** in this environment (no Postgres client). The unit tests
   cover the Tuscaloosa-shaped cases from the issue with mocked rows.

## Local verification

- `PYTHONPATH=. python3 -m pytest tests/test_api_money_flow_spending_4217.py tests/test_money_flow_not_served.py -q` → 11 passed
- `npx vitest run src/pages/town/town.test.tsx` → 34 passed

## Issue Done when

| Check | Met? |
|---|---|
| Leaves out denied / withdrawn / only-presented / only-discussed | Yes (`outcome_is_approved`) |
| Leaves out private projects | Yes (`is_public_spend` EXISTS on public amount types / non-developer funding) |
| No double-count of same project (or drop total) | Yes (dedupe by `subject_key`, keep largest) |
| Town pages show the lens again (`placeTabs`) | Yes |
| A test covers each case | Yes |

## Verdict

`approve-with-nits` — ready to merge once required CI is green (and #4453 unblocks conventions if needed).
