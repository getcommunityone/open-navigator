---
pr: 3958
branch: test/1792-budget-outcome-fixtures
title: "test(llm): outcome-axis known-answer fixtures for the budget topic"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 2; read-only pass over the range, passages sampled and each label traced to its case rule)
verdict: approve-with-nits
---

# PR Review: test(llm): outcome-axis known-answer fixtures for the budget topic

## Summary
The PR adds the first `outcome`-axis known-answer passages (one slice of #1792): 53 per budget proposition, 31
directional and 22 negatives, covering every required section 3.1 case, plus a test that pins the bars and the doc
rules that map each case to its outcome label. The free dry run lists no fixture problems and sends nothing; no paid
run is started. Verdict **approve-with-nits**.

## Scope of Change
- Files changed: 3 (+~670 / -1)
- Areas touched: packages (llm tests and fixtures) / web_docs
- Commits: `d906ab75` test(llm): outcome-axis known-answer fixtures for the budget topic
- Range reviewed: `715991fa..d906ab75`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The passages are fictional test fixtures, labelled as such in the file and
  the doc, and never reach a served path.
- Personal data: clean. Invented surnames and places only; residents are unnamed ("Resident").
- Destructive or bulky data changes: clean (one YAML fixture grows).

## Strengths
- Each passage ends with an explicit action, so the known answer follows from the text, not from the case name.
- Wrong-topic passages expect `no_item`, which the wrong-topic consistency check accepts.
- Label spread covers every outcome a budget item can reach except `unclear`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- The passages come from templates, so wording repeats across items more than real transcripts do; the paraphrase
  variant still tests wording changes in the question, not the passage. Worth varying when other topics are written.
- No `unclear` items; the bars don't need them, but one or two would exercise the "decision made, passage doesn't show
  which" label.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `test/1792-…`, `Refs #1792` |
| Conventional Commits | ✅ | co-author trailer present |
| No fabricated data | ✅ | fixtures stay in tests |
| Shared libraries | ✅ | llm validation, propositions, store and screen tests run |
| Docs | ✅ | design section 3.13 updated |
| GPU and paid compute | ✅ | dry run only; nothing sent |
| Tests | ✅ | new pinning test |

## Test Coverage
`validate_propositions --topic budget --dry-run`: no problems, nothing sent. `pytest` on test_validate_propositions and
test_propositions: 61 passed; store and screen tests: 30 passed.

## Verdict
approve-with-nits. Merge once the four required checks are green.
