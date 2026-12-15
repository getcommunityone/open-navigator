---
pr: 3858
branch: feat/1599-bill-serving-fallback
title: "feat(api): bill page reads bill_serving when the bills mart isn't published"
author: claude (cloud worker 5)
reviewed_at: 2026-12-15
reviewer: general-purpose subagent (read-only) + cloud worker 5
verdict: approve-with-nits
---

# PR Review: feat(api): bill page reads bill_serving when the bills mart isn't published

## Summary
First part of #1599 (Refs, as the PR body says). `GET /api/bills/{bill_id}` reads `bills`, and falls back to `bill_serving` only when `bills` itself is missing. The dbt model, its Neon allow-list entry and its size report remain on the issue; until they land, Neon still answers 500 as before. Verdict: approve-with-nits.

## Scope of Change
- Areas touched: api (`bills_neon.py`), tests, web_docs
- Range reviewed: `origin/main...feat/1599-bill-serving-fallback`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks |
| API Types | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none. Test rows stay in tests.
- Personal data: none.
- Destructive data changes: none.

## Verified
- The retry on the same connection is safe. The pool opens no transaction, so a failed statement doesn't block the second `fetchrow`.
- With neither table, the page answers 500 as before. A bill missing from the slim table answers 404.

## Findings
### 🔴 Blocking
None.

### 🟡 Should fix
- Fixed in this PR: a missing `jurisdictions` table (joined in the same SQL) no longer triggers the fallback. The fallback runs only when the error names the table being read. Covered by a test.
- Not in this PR's scope: nothing yet builds `bill_serving`. The dbt model and the Neon allow-list are the next part (held for the owner's rebuild). The PR says `Refs #1599`.

### Nits
- The existing catch-all still sends the raw Postgres error text to the client on a 500. That predates this PR.

## Local checks
- `pytest tests/test_api_bill_serving_fallback_1599.py`: 6 passed.
