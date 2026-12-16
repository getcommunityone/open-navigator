---
pr: 3873
branch: feat/3121-pass1-batch-queue
title: "feat(llm): Pass 1 batch queue in the plan's order up to the month's Gemini limit"
author: jcbowyer (cloud worker 7)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve
---

# PR Review: feat(llm): Pass 1 batch queue in the plan's order up to the month's Gemini limit

## Summary
This adds a queue builder for Pass 1 batches. It orders candidate meetings by the rollout plan and keeps each
meeting's batch worst case inside what this month's Gemini budget leaves. It sends nothing and spends nothing. It
reuses `slice_worst_usd` and `llm.usage.budget`, so its numbers match `submit`'s cap and the guard. Approve.

## Scope of Change
- Files changed: 3 (one new module, its tests, one doc section)
- Areas touched: packages (llm), web_docs
- Commits: one, `feat(llm): Pass 1 batch queue in the plan's order up to the month's Gemini limit`
- Range reviewed: `origin/main...HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at review time; must be green before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean.
  - Nothing is served.
  - The limits come from `llm.usage.budget`.
  - The worst-case costs come from `prices.yaml` through `slice_worst_usd`. That function raises when there is no
    sourced batch rate; it never guesses.
- Personal data: clean.
- Destructive data changes: none.

## Strengths
- The stop is strict, and a test checks that a cheaper, lower-priority meeting can't jump the order.
- `--remaining-usd` can only lower the limit, never raise it past what the logs leave (tested).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- Reading `body_kind` from the body's name uses keywords. "Board of Selectmen" counts as council/commission, which is
  right, but a body named only "Commission on Aging" also counts as council/commission. Once the warehouse candidate
  list carries a real body type, prefer it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/3121-…`, `Refs #3121` |
| Conventional Commits | ✅ | |
| New Python in `packages/` | ✅ | `python -m llm.gemini.audio_queue` |
| GPU and paid compute | ✅ | Nothing paid runs |
| Docs | ✅ | `diarization-rollout.md` |
| Tests | ✅ | 10 tests pass |

## Test Coverage
Run locally: the 10 queue tests. Also checked: the module imports only from `llm` and the standard library.

## Verdict
**approve.**
