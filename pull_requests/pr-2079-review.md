---
pr: 2079
branch: feat/2073-spend-panel
title: "Spend panel on the batch-jobs page"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: claude (coordinator review of a subagent-built change); supersedes the automated #648 pass
verdict: approve-with-nits
---

# PR Review: Spend panel on the batch-jobs page

## Summary
- **API:** admin-only `GET /api/batch-jobs/spend?days=` reads `gold.llm_cost_daily` (#2075). It returns today, last 7
  days and last 30 days, plus rows by day × stage × model and `as_of`, the last usage load.
- **Panel:** `SpendPanel` on `/admin/batch-jobs` shows the totals and the last 7 days by stage. Unpriced cost shows
  "—", never $0.
- Docs are in `llm-usage-tracking.md`, and API types are regenerated.

## Verification
- pytest: 4 tests (totals, nulls, missing table, admin gate, bad `days`), with a fake DB and TEST_PG_DSN unset.
- vitest: 9 tests. tsc is clean.
- Live read-only check against the local warehouse: `load_spend(conn, 7)` returns today $18.14 (59,990 calls, 7
  unpriced), last 7 days $22.86 and last 30 days $154.39 (18,659 unpriced), with as_of 2026-12-06 07:23. The top
  row is `jev_propositions` at $17.33, matching `llm.usage.report` and session 3c's figure.

## Scans
Secrets: clean. Fabricated data: none; unknown cost stays null and renders "—". Personal data: none.
Destructive changes: none; it's read-only.

## Findings
### 🔵 Nits
- The query names `gold.` literally instead of resolving `API_DB_SCHEMA`. That's fine for an admin route over
  gold-only marts.
- 18,659 unpriced calls in 30 days are mostly models with no `prices.yaml` entry. Worth adding prices so the total is
  complete.

## Verdict
**approve-with-nits.**
