---
pr: 3849
branch: feat/3031-wire-budget-guard
title: "feat(usage): wire the spending budget into the analyze launcher and show it on the batch-jobs page"
author: jcbowyer (cloud worker 7)
reviewed_at: 2026-12-15
reviewer: general-purpose reviewer subagent and coordinator
verdict: approve
---

# PR Review: feat(usage): wire the spending budget into the analyze launcher and show it on the batch-jobs page

## Summary
This is the second slice of #3031. The analyze launcher asks `llm.usage.budget` before each jurisdiction's paid call.
At the default daily budget of $0 it makes no paid call, writes one STOP line and exits 0. The PR also adds
`GET /api/batch-jobs/llm-budget` and a Budget panel on the batch-jobs page. A read-only reviewer found one real bug
and two nits. All three were fixed in 1b7f253 and each has a test. Verdict: approve once required CI is green.

## Scope of Change
- Files changed: 12 (+662 / -12), not counting the generated `api.types.ts`
- Areas touched: packages (llm, scrapers launcher), api, web_app, web_docs
- Commits:
  - 85151ac feat(usage): wire the spending budget into the analyze launcher and show it on the batch-jobs page
  - 1b7f253 fix(usage): budget panel reports monthly blocks; launcher model fallback and check errors
- Range reviewed: `936e00e89c83..1b7f253c3592`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time; must be green before merge |
| Documentation Build | pending |
| Backend Tests | pending |
| API Types | pending |
| PR conventions | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No keys or tokens; the budget env vars are numbers.
- Fabricated data: clean. Every dollar figure comes from the usage logs. A missing limit shows `—`, never $0.
  Unpriced calls are counted, not priced. The dollar amounts in the tests stay in the tests.
- Personal data: clean. Usage rows hold model, stage and cost only.
- Destructive data changes: none.

## Strengths
- The guard fails closed. A check that crashes stops the step the same way as an over-budget answer.
- The tests run the real shell functions with a fake interpreter, in the same way as the #773 tests.
- The STOP line is tested so it doesn't trip the Gemini-402 "top up credits" banner.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Fixed in 1b7f253:** `budget.py` `budget_summary` set `paid_jobs_blocked` from the daily limit only. With a spent
  month, the panel said "$0.00 of $10.00 spent today." while the launcher refused every jurisdiction.
  - Verified by the reviewer with one $210 row.
  - Fix: the monthly total now counts, `blocked_by` names each limit reached, and the panel sentence names a
    monthly block.
  - Tests: `test_budget_summary_blocks_when_the_month_is_spent`, `test_budget_summary_one_model_over_its_limit_names_it`,
    and the vitest case "says when the month is spent".

### 🔵 Nits / suggestions (Minor)
- **Fixed:** the launcher's Gemini fallback skipped `GOVERNANCE_GENAI_MODEL`, which the worker's
  `default_flash_lite_model()` uses. Test: `test_full_tier_falls_back_to_the_governance_model_like_the_worker`.
- **Fixed:** a crashed check dropped its stderr, which left an empty reason. The STOP line now prints `check failed:`
  and the last error line.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/3031-…`; `Refs #3031`, because this is one slice; the issue has all four parts |
| Conventional Commits | ✅ | Both commits, with co-author trailer |
| No fabricated data | ✅ | See scans |
| New Python in `packages/` | ✅ | `budget_summary` is in `packages/llm`; nothing new in `scripts/` |
| dbt for transformations | ✅ | No SQL logic added |
| Docs | ✅ | `web_docs/docs/development/llm-spending-budget.md` updated |
| Telemetry and logging | ✅ | The route follows the file's existing pattern (`logger.exception`) |
| Tests | ✅ | Each behaviour has a test that fails without it |
| Shared libraries | ✅ | All of `packages/llm/tests` ran (964 passed), plus the root batch-job tests |

## Test Coverage
Run locally on Python 3.11, in the same setup as CI:
- `packages/llm/tests`: 964 passed
- root tests `-k "batch_job or analyze or budget or spend"`: 281 passed
- the budget and launcher files: 50 passed
- vitest batch components: 18 passed
- `tsc --noEmit` and eslint: clean
- `bash -n` on the launcher: clean

Not covered: a real end-to-end nightly run, because that would make paid calls.

## Verdict
**approve.** Merge once the required checks are green.
