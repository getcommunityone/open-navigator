---
pr: 4094
branch: feat/4088-spend-paid-with
title: "feat(usage): show how each model cost was paid, and price every call that worked (#4088)"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: the authoring session, with the CI scans
verdict: approve-with-nits
---

# PR Review: how each model cost was paid

## Summary
The Spend panel says how each cost was paid, shows what was billed rather than list price, counts failed calls apart from
unpriced ones, and prices audio calls at the audio rate. This is the author's own review; nobody else has read the code.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. `llm_payment_source` starts empty, so anything unconfirmed says "Not recorded".
- **Personal data:** none.
- **Destructive changes:** none. The two cost tables are rebuilt from bronze.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (fixed in the branch)
1. `dbt seed` fails on a database seeded before this change, because the price seed has a new column. The docs now give the
   one-time `alter table`.
2. The note said failed calls returned nothing to price. Four did have a cost, so it now gives only the count.

### 🔵 Nits (left)
- On a phone the Cost and Paid with columns need a sideways scroll, as Cost did before.
- The few prompt tokens in an audio call are priced as audio, so the cost errs slightly high.

## Checked on real data (2026-12-16)
- Local rebuild: 396,644 calls, one row each; no call that worked lacks a cost (it was 641); 38,956 failed. dbt: 54 passed,
  1 warning (the provider list in `stg_llm__call` misses two providers, as on `main`), 0 errors.
- The panel, with the endpoint's real output, at 1400 px and 390 px: no page errors.
- `packages/llm` tests: 1,856 passed. 4 fail only where `.env` holds real keys (#4093). Page tests: 3,218 passed.

## Verdict
Approve with nits.
