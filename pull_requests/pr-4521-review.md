---
pr: 4521
branch: fix/4485-money-moves-public-spending
title: "fix(api): Money Moves counts only approved public money items, with an ⓘ (#4485)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 7ea919bfc30ca19a5a8296a43aac63ba47d1bbc4
verdict: approve-with-nits
---

# PR Review: Money Moves counts only approved public money items (#4485)

## Summary

The town page's "approved public spending" figure used each decision's `net_dollar_impact`, so a decision with one
small public line could show a developer's whole project. It now shows the largest public money item of each approved
decision, leaves out revenue, a company's investment in a tax abatement, proposals, scenarios, estimates and requests,
refuses negated approvals, drops the unchecked contract fold-in, and explains itself behind an ⓘ.

## Checks

- Read-only run against the local warehouse, main vs this branch: Alabama went from $484.6M (topped by two tax
  abatements counted as spending) to $135.2M of budgets, bonds and contracts; Tuscaloosa from $33.4M to $31.7M. Query
  time for a state fell from 4 to 6 s to about 1 s.
- pytest: spending, money-flow, places and cache allowlist tests pass, with new tests for each rule.
- tsc clean; API types regenerated.

## Rules

- No fabricated data / prove every claim: the figure now comes only from items that are public money and approved, and
  the ⓘ says what is in and out and that amounts come from AI readings. An empty lens shows "—".
- Docs updated: `web_docs/docs/development/your-town-pages.md`.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### Nits

- The filters are word lists over AI-extracted items; a badly extracted item can still pass. The ⓘ says to check the
  decision before quoting it.
- `MoneyMovesTeaser` and `HomeMoneyAndSnapshot` show the same lens headline without the ⓘ; the issue asked for the
  town page.
- The dbt macro `civic_outcome_polarity` keeps the "disapproved" weakness; logged as its own issue.
