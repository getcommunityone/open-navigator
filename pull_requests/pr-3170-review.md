---
pr: 3170
issue: 3124
branch: fix/3124-collect-analyze-batch-rerun
title: "fix(llm): collect-analyze-batch can be run again after it fails partway through"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: fix(llm): collect-analyze-batch can be run again after it fails partway through

## Summary

`run_collect_analyze_batch` now saves its progress on each manifest item as it goes, instead of once at the end:
`collected` once the result is settled, `finished` and `report_file` before the report is written. A collect that dies
partway through can therefore be run again. The rerun doesn't settle a result twice (the `FileNotFoundError` in the
issue came from that), doesn't write a second report, and doesn't resubmit a follow-up batch that was already created.
A follow-up `create` that fails without a refusal keeps its reservation, records it as `unconfirmed_pending_files`, and
carries it into the meeting's report as `unconfirmed_batch_usd`, which `spent_on_disk` counts. Every item in the
issue's "Done when" has an offline test with fakes. No real API is called.

## Rubric

| Rule | Result |
|---|---|
| Issue first | Branch `fix/3124-…`, body `Closes #3124`; the issue has all four parts |
| Conventional Commits | `fix(llm): …` with both trailers |
| No fabricated data | Nothing served; `unconfirmed_batch_usd` is a recorded worst-case reservation, labelled as such |
| New Python in `packages/` | Change is in `packages/llm`; nothing in `scripts/` |
| Secrets / personal data / privacy | None in the diff |
| Destructive data changes | None; `data/cache/` is only written by the CLI at run time |
| Docs with the change | `topic-sentiment-diarization-plan.md`, Message Batches bullet |
| Tests first | The new test failed with the issue's `FileNotFoundError` before the fix |
| Cap rules (#3084, #3097) | The tests assert `spent_on_disk` equals report costs plus the unconfirmed worst case, and stays under the cap |

Checks run locally: `pytest` on the whole backend (5900 passed, 97 skipped), `packages/llm` (1190 passed),
`test_analyze_cli.py` (29 passed), and `ruff check` on the changed files (clean). CI not awaited.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nit

- `unconfirmed_batch_usd` holds the dropped create's worst case for good. The issue allowed "released or recorded".
  Recording is the only choice that can't under-count, because a dropped connection doesn't prove the batch wasn't
  queued. To free that room later, a check against `messages.batches.list` would be needed.
- If the process dies right after `messages.batches.create` returns but before the manifest records `next_batch_id`,
  a rerun would create the follow-up again. The reservation is new and counted, so the cap holds, but the money would
  be spent twice. The window is one file write; this was the behaviour before the PR too.
- The settle in `_batch_attempt` happens before `collected` is saved. A kill between the two settles it again on the
  rerun. That over-counts, which is the safe direction.
- `ruff format --check` reports drift in both Python files that is already on `main`. Left alone, so the diff stays
  readable.

## Verdict

**approve-with-nits.** The fix meets the issue's "Done when" and keeps `spent_on_disk` from under-counting. The nits
are judgement calls or narrow windows this PR doesn't widen.

## Coordinator review (overnight loop, 2026-12-11 03:5x CST)

Took over after 60+ idle minutes. CI required checks were green on the previous head; bot verdict approve-with-nits, no blocking findings. Read the diff: per-item collected/finished/report_file progress is saved atomically (tmp file + replace) before each report, so a rerun neither settles a result twice nor writes a second report, and a failed follow-up create keeps its reservation as unconfirmed_batch_usd (never released, counted in spent_on_disk). Both crash points are tested. No paid call is made by this PR.

Coordinator verdict: approve-with-nits.
