---
pr: 3990
branch: feat/3973-gemini-free-daily
title: "feat(llm): free-key daily planner for the Gemini audio pass"
author: claude (cloud worker 4, round 5)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(llm): free-key daily planner for the Gemini audio pass

## Summary
Adds `python -m llm.gemini.free_daily`: free-key selection (untagged keys count as paid), the 402 set-aside rule with the meeting re-queued to another free key, worker stop rules (quota, 402, three failures in a row), the owner's data-center-first order, and a real-run path that calls the existing `run_transcribe` with `allow_paid_keys=False` and refuses any non-free key. No model was called; the module never imports Claude. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 3 (packages/llm, web_docs)
- Commit: feat(llm): free-key daily planner for the Gemini audio pass

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see the PR checks |
| Documentation Build | see the PR checks |
| Backend Tests | see the PR checks |
| API Types | see the PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The dry run prints key names and tags only, never values.
- Fabricated data: none served.
- Personal data: none.
- Destructive data changes: none. Paid compute: the run refuses paid keys; nothing was run.

## Strengths
- Two guards against paid spend: key selection and a refusal in `run_workers`.
- The order follows the owner's 2026-12-16 comment on #3973.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `cap_usd=1.0` is passed although free calls bill 0; a lower cap (or 0 with a free-tier check) would make the intent plainer.
- The key-named 402 report is only logged; a durable record can come with the scheduler slice.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch name | Yes | #3973 |
| Conventional Commits | Yes | |
| New Python in packages/ | Yes | argparse `main()` |
| GPU and paid compute | Yes | no run; paid keys refused |
| Docs with the change | Yes | `batch-jobs-stage-counts.md` |

## Test Coverage
- `packages/llm/tests/test_free_daily_3973.py`: 8 pass (fakes). 574 pass with the existing gemini, audio_queue and failures tests.

## Verdict
approve-with-nits. Merge once the required checks are green.
