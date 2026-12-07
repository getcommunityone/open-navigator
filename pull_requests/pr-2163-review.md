---
pr: 2163
branch: fix/2091-cents-parser-decimal
title: "fix(data): keep the decimal point when parsing dollar amounts with cents"
author: claude (agent session)
reviewed_at: 2026-12-06
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(data): keep the decimal point when parsing dollar amounts with cents

## Summary
The bronze cast stripped every comma from `financial_items[].amount`, so a decimal comma merged the cents into the dollars (100× inflation on six served decisions). A new `parse_money_amount` macro parses each number format and leaves free text NULL. A narrow guard in `int_civic__item_signals` corrects amounts already appended to the append-only `event_financial_item`. Known-answer dbt tests and `db` pytests pin both. The fix stays in dbt, as CLAUDE.md requires. The warehouse repair is correctly left to the owner (#2165).

## Scope of Change
- Files changed: 9 (+299 / -10)
- Areas touched: dbt_project / tests / web_docs
- Commits: cfd38a7 fix(data): keep the decimal point when parsing dollar amounts with cents (#2091)
- Range reviewed: `61324da..cfd38a7`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The guard serves the figure written in the decision's own text, never an invented one. The known-answer amounts sit in tests only.
- Personal data / privacy: clean.
- Destructive or bulky data changes: none in the PR. The `event_financial_item` repair, which may delete rows, is written up as an owner step and tracked in #2165, not done here.

## Strengths
- Root cause shown, not guessed: the old expression reproduces all six stored values on Postgres (`test_parse_money_amount_2091.py`).
- The macro's regexes are anchored. Malformed groups (`1,2,3`) and free text stay NULL instead of being coerced.
- The guard is narrow: exact 100×, non-zero cents, and the figure must appear in the same decision's text.
- `dbt ls` downstream was checked and listed.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `int_civic__item_signals.sql` (`decision_fiscal_items`): the guard is a heuristic that stays after #2165 repairs the source rows. It could in principle divide a real amount that happens to be exactly 100× a cents figure in the same text (for example a $5,025 item beside "$50.25"). The risk is low given the non-zero-cents and exact-match rules. Consider removing it once #2165 is done and the plausibility test passes on the warehouse.
- A lone `1.234` parses as 1.234 (point decimal). That's documented and consistent with US formatting, but a European-style thousands value with one group would read 1000× small. The prompt fix (#2166) is the real guard.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/2091-…`, `Closes #2091` |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| New Python in `packages/` | n/a | No Python logic; `scripts/` untouched |
| dbt for transformations | Yes | Parsing and correction both in dbt macros |
| Naming | Yes | No `dim_`/`fact_` |
| Keys | n/a | No schema change |
| Calendar years | n/a | |
| Docs | Yes | `code-walkthrough.md` #2091 section |
| Tests | Yes | dbt known-answer test, plausibility test, two `db` pytests; would fail before the fix |
| Shared libraries | n/a | |

## Test Coverage
- Full `pytest`: 4606 passed, 94 skipped; `db` tests ran on a throwaway Postgres 16 with `REQUIRE_DB_TESTS=1`.
- `dbt parse` OK; known-answer test 0 rows on a throwaway Postgres.
- Not run against the real warehouse (not reachable).

## Verdict
approve-with-nits. Merge once the required CI is green, then run the owner steps in the PR body (#2165).
