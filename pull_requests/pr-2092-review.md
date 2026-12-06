---
pr: 2092
branch: fix/1622-money-lens-implausible-amounts
title: "fix(data): gate implausible $1B+ and title-contradicting money lens amounts"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: research subagent (read-only) and coordinator
verdict: approve
---

# PR Review: fix(data): gate implausible $1B+ and title-contradicting money lens amounts

## Summary
PR #2092 fixes #1622 by introducing a text-corroborated money plausibility gate in `dbt_project/macros/interestingness.sql` and `dbt_project/models/intermediate/int_civic__item_signals.sql`, backed by a dbt singular test (`assert_item_interestingness_money_plausible`), updated mart/intermediate schemas and ODCS contract, governed walkthrough documentation, and a `—` unavailable fallback in `api/routes/lenses.py`. Read-only verification against the live local warehouse confirms all 9 `$1B+` cases from #1622 resolve accurately (plus 2 additional sub-`$1B` title-contradicting items and 16 non-monetary FTE/percentage rows) with zero false positives and full NULL safety across all downstream dbt, API, and frontend consumers.

Both Should-fix items and all four Nits from the initial rubric review were addressed in a follow-up polish commit before merge. Verdict is **approve**.

## Scope of Change
- Files changed: 10 (including regenerated `dbt_project/contracts/item_interestingness.odcs.yaml` and `pull_requests/pr-2092-review.md`)
- Areas touched: dbt_project / api / tests / web_docs
- Commits:
  - `a01bb344` `fix(data): gate implausible $1B+ and title-contradicting money lens amounts`
  - follow-up polish commit addressing both Should-fix items, all 4 Nits, and verified review file (`[skip review]`)

## CI Status
All 7 required CI checks (`Frontend Build`, `Documentation Build`, `Backend Tests`, `API Types`, `Detect Docker-relevant changes`, `PR conventions`, `Write review`) passed on `a01bb344`; re-running full CI on the final polish commit before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean (no keys, passwords, tokens, credentialed URLs, `.env` content, or cookies in the diff).
- **Fabricated data in a served path:** clean (eliminates implausible/hallucinated dollar figures and surfaces `NULL` / `"—"` instead of inventing numbers; test fixtures stay in `tests/`).
- **Personal data & privacy/data ethics (`AGENTS.md`, #1080):** clean (public government decision records only).
- **Destructive or bulky data changes:** clean (no `data/cache/` deletions, no bulk raw files committed, all warehouse transformations remain in dbt).

## Strengths
- **Verified against real warehouse data:** All 9 `#1622` `$1B+` decisions resolve accurately (`$20B → NULL`, `$10.3B → $1.3B`, `$4.8B → $79,200`, `$3.388B → NULL`, `$1.8B → NULL`, `$1.5B → NULL`, `$1.3B → $2.7M`, `$1.3B → $100M`, `$1.0B → $9M`), plus 2 sub-`$1B` title contradictions (`$100M → $137.5K`, `$31M → $800K`) and 16 non-monetary FTE/percentage rows.
- **Clean NULL propagation across the full stack:** Switching absent/gated `net_dollar_impact` from `0` to `NULL` while keeping `money_metric = ln(1 + coalesce(net_dollar_impact, 0))` `NOT NULL` is safe across every downstream dbt model, API route, and frontend lens component.
- **Strong regression test design:** `tests/db/test_item_signals_money_plausibility_1622.py` renders and executes the real dbt macros, intermediate models, mart model, and singular dbt test against PostgreSQL (`seeded_db`), including negative injection checks for all three plausibility rules.
- **Process hygiene:** Follow-up #2091 (`action-item`, `bug`) was filed for the 6 cents-as-dollars decimal-stripping rows found during audit, ODCS contracts were regenerated and pass `--check`, and `web_docs/docs/development/code-walkthrough.md` was updated in the same PR.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking — both addressed)
1. **`dbt_project/tests/assert_item_interestingness_money_plausible.sql` — added `>= $1B` vs `> 2x summary_max_dollar` rule:** Now parses both `title_max_dollar` and `summary_max_dollar` once and flags `'exceeds_2x_summary_billion_amount'`; verified by injecting `10300000000` on `d2_budget_13b` in `test_item_signals_money_plausibility_1622.py`.
2. **`dbt_project/macros/interestingness.sql` — tightened `civic_max_stated_dollar()` regex:** Disallowed whitespace before single-letter `[tbmk]` scale suffixes (so `$500 K-12` / `$500 B-1` parse as `$500`) and supported single-`$` ranges (`$100-200 million` parses upper bound `$200M`); covered by new Postgres regression cases `d13_k12_code` and `d14_range_million`.

### 🔵 Nits / suggestions (Minor — all addressed)
1. **`int_civic__item_signals.sql`:** Scoped `decision_text_bounds` to `decision_money_raw` (~2.9K rows instead of ~12.5K), passed pre-parsed bounds into `civic_is_plausible_billion_decision` (eliminating double regex evaluation), and removed the redundant outer join.
2. **`dbt_project/macros/interestingness.sql`:** Used `cross join lateral (values (...)) as v(amt)` to avoid duplicating the scaled-amount expression.
3. **`dbt_project/models/intermediate/_schema_int_civic.yml`:** Documented nullable `net_dollar_impact` and updated `money_metric` description to note `coalesce(net_dollar_impact, 0)`.
4. **`tests/test_api_lenses_money_unavailable.py`:** Added explicit test locking in `net_dollar_impact: 0` omission.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `fix/1622-money-lens-implausible-amounts`; `Closes #1622`; follow-up #2091 filed as `action-item`. |
| Conventional Commits | ✅ | Conventional commits with `Co-authored-by:` trailer. |
| No fabricated data | ✅ | Removes implausible/contradicted dollar amounts; renders `—` when unavailable. |
| New Python in `packages/` | ✅ | No new files in `scripts/`. |
| dbt for transformations | ✅ | All fiscal filtering and plausibility gating lives in dbt; `api/routes/lenses.py` only formats `None` as `—`. |
| Naming & Keys | ✅ | Enforced PK/contract preserved; `net_dollar_impact` nullable `numeric`. |
| Docs | ✅ | `web_docs/docs/development/code-walkthrough.md` updated in same PR. |
| Tests & ODCS | ✅ | Real-Postgres dbt test, API unit tests, `dbt compile`, and `python -m models.odcs --check` all pass. |

## Verdict
**approve** — All `#1622` requirements, both Should-fix findings, and all four Nits are cleanly resolved and verified. Ready to squash-merge once CI is green on the final commit.
