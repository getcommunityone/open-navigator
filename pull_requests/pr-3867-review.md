---
pr: 3867
branch: feat/3054-legislation-page-parser
title: "feat(scrapers): read ordinance and resolution list pages and name code publishers by rule"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 2)
verdict: approve-with-nits
---

# PR Review: feat(scrapers): read ordinance and resolution list pages and name code publishers by rule

## Summary
First slice of #3054: pure parsing rules for ordinance and resolution list pages, plus a code-publisher classifier. No
fetching, no bronze writes, no model, so no scraping-rule exposure yet. Values are copied from the page and a test
checks that. Verdict: approve-with-nits.

## Scope of Change
-  6 files changed, 372 insertions(+)
- Areas touched: packages (scrapers), web_docs
- Commits: 81a27c5b feat(scrapers): read ordinance and resolution list pages and name code publishers by rule
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at time of writing; see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data in a served path: none; the fixture is synthetic and labelled, and it stays in tests.
- Personal data: none. Destructive data changes: none.

## Strengths
- The owner's rule (no paid model per page) is followed; output shape matches the bronze contract.
- Page order is kept by source position; duplicate links are dropped.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `actions.py`: "second reading" maps to `introduced`; `legislative-item-model.md` keeps second reading pending
  unless a state rule says final adoption. Consistent today, but the dbt step should apply
  `local_legislation_final_reading` to page rows too.
- Free-text titles from list items may carry trailing words like "adopted"; the cell path for tables avoids it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch names issue | Yes | #3054 |
| New Python in packages/ | Yes | scrapers |
| No paid model per page | Yes | |
| Public laws (no chapter text) | Yes | URL only |
| Docs with the change | Yes | `legislative-item-model.md` |

## Test Coverage
`test_legislation_actions_3054.py`: 20 passed locally.

## Verdict
approve-with-nits.
