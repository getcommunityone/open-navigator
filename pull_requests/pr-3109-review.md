---
pr: 3109
branch: perf/3097-pass2-cost
title: "perf(llm): cut Pass 2 cost with a transport retry, cached prefix and Message Batches"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (re-review after the blocking fix; findings traced in code and reproduced with fakes)
head_sha: 9265a8d2c
verdict: approve-with-nits
---

# PR Review: perf(llm): cut Pass 2 cost with a transport retry, cached prefix and Message Batches

## Summary

The PR cuts Pass 2 (Claude) cost in three ways:

- One rule (`meeting_pass2.next_action`) decides what happens after each attempt. A dropped connection or an unreadable reply is retried once on Haiku. Only a reply that parsed and failed a content check goes to Sonnet.
- The instructions are a cached prefix, and cache reads and writes are priced separately from `prices.yaml`.
- A Message Batches path (`analyze-batch` / `collect-analyze-batch`) runs Pass 2 at half price.

The earlier review found one blocking bug: a follow-up batch checked the cap against the follow-up meetings' spend only. Commit 9265a8d2c fixes it. The manifest now carries every meeting in the run, and each follow-up stage checks the cap against the whole run. I re-ran my earlier repro, and it now holds the cap. The new regression test fails on the code before the fix and passes on it.

I found no remaining path where `--cap-usd` can be passed. I found one theoretical under-count, recorded as nit 6, and it needs a reply with no usage, which the API doesn't send. All prices come from `prices.yaml`. One should-fix remains: collect can't be rerun after it fails partway through. It only over-counts, so it is filed as #3124. The verdict is **approve-with-nits**. Merge once the required checks pass on 9265a8d2c.

## Scope of Change

- Files changed: 7 (+1,073 / -90, excluding this review file)
- Areas touched: packages (`llm.claude`, `llm.gemini`, `llm.usage`), web_docs
- Commits:
  - 9bd1f0976 perf(llm): cut Pass 2 cost with a transport retry, cached prefix and Message Batches (#3097)
  - 681438311, 6476c40e9 merges of `origin/main`
  - 2752ce24c docs(pr-3109): auto-write rubric review [skip review] (CI bot; replaced by this file)
  - 349a9582f docs(pr-3109): rubric review, request changes on the follow-up batch cap
  - 9265a8d2c fix(llm): count the whole run's spend when a follow-up batch checks the cap
- Range reviewed: `b8589e710..9265a8d2c`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending on 9265a8d2c (passed on 2752ce24c) |
| Documentation Build | pass |
| Backend Tests | pending on 9265a8d2c (passed on 2752ce24c) |
| API Types | pending on 9265a8d2c (passed on 2752ce24c) |
| PR conventions (linked issue) | pass |
| CodeQL | pass |

GitHub reports the branch as mergeable, two commits behind `main`. Neither of those commits touches `packages/llm`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. There are no keys, tokens or credentialed URLs in the added lines.
- **Fabricated data in a served path:** clean. Nothing in `api/` or `web_app/` changed. The cost table in the plan doc is replayed from the 60 saved reports. I re-derived its totals: 60 Haiku reads cost $0.390, and 17 Sonnet attempts cost $1.753.
- **Personal data:** clean. No served path changed, and the test fixtures are the existing ones.
- **Destructive or bulky data:** clean. `_batches_dir()` creates `data/cache/claude_batches/` and deletes nothing. No cache files are committed.

## Strengths

- **Bounded retries.** `next_action` allows at most one retry per model, so a meeting makes at most four calls (Haiku, a Haiku retry, Sonnet, a Sonnet retry). `run_analyze` reserves exactly that worst case with `worst_case_usd(..., retries=RETRIES_PER_MODEL)` before the first call.
- **Pricing errs high.** `estimate_usd` charges the prefix at `max(write, input)` and the output at its cap. `cache_rates` assumes the dearest rate when one is missing. The new `cache_write_usd_per_1m` rates (1.25 times input, interactive and batch) are sourced and dated in `prices.yaml`.
- **Batch reservations come first.** Each request's worst case is written to `*-pending.json` before `batches.create`, and the create client uses `max_retries=0`. Only a refusal that isn't a 200 releases a reservation. A result that never came back is counted at its worst case. Errored, canceled and expired requests are counted at $0, and the API doesn't bill them.
- **The fix covers every stage.** Stage 1 records every meeting in the run, the ones left out included. Each later stage passes that list on and extends it.
- `escalation_reasons` is now filled for every Sonnet escalation, with a fallback for old reports that have no checks.

## Findings

### 🔴 Blocking (Critical)

None. The earlier blocking finding is fixed. In `packages/llm/src/llm/gemini/audio_extract.py`, `_submit_stage` (lines 2131-2133) now runs `spent_on_disk` over `run_video_ids` plus the current stage's meetings. The manifest stores that list (line 2168), and `run_collect_analyze_batch` passes it on (line 2369). I checked the fix three ways:

- My earlier repro, `/tmp/claude-1000/s/975185447060/scratchpad/3097-review/test_repro_cap.py`, now passes.
- Run against the code before the fix (`audio_extract.py` from 349a9582f, on a scratch copy of `packages/llm/src`), `test_a_follow_up_batch_counts_the_whole_runs_spend_against_the_cap` fails. It sends a second batch (`assert 2 == 1`).
- On this head the same test passes.

### 🟡 Should fix (Important, non-blocking)

1. **`audio_extract.py:2318-2380`: `collect-analyze-batch` can't be rerun after it fails partway through. Filed as #3124 (action-item).**
   - **What's wrong.**
     - The manifest is written once, at the end (`collected: True`).
     - If the follow-up `batches.create` raises a connection error, the meetings that already finished have their reports written and their pending files deleted.
     - On a rerun, `_batch_attempt` calls `PendingRequests.load()` on a deleted file and raises `FileNotFoundError`.
     - Meetings that were settled but not finished are settled again, so their cost is counted twice.
     - The follow-up reservation is not in the old manifest, so it stays on disk at its worst case.
   - **Impact.** Every error here over-counts, so the cap still holds, but finishing the batch means editing files by hand.
   - **How I verified it.** I traced the code. `clear()` unlinks the file, and `load()` reads the path without checking that it exists. The manifest is written only after the follow-up submit.
   - **The fix.** See #3124: a per-item `collected` flag, or count a missing pending file as settled when the meeting already has a report from this batch.

### 🔵 Nits / suggestions (Minor)

1. **`audio_extract.py:1412`: `run_batch`'s pre-check is out of step with `run_analyze`.**
   - The pre-check still counts Claude as Haiku + Sonnet, with no retries and no cache-write premium.
   - Near the cap, `batch` can transcribe a meeting and then `analyze` refuses with exit 2. The cap holds and the transcript is kept, so nothing is lost.
   - Fix: use `worst_case_usd(..., retries=p2.RETRIES_PER_MODEL)` there.
2. **`meeting_pass2.py:686-720`: a Sonnet retry row has empty `escalation_reasons`.**
   - Reproduced with fakes: Haiku fails a check, then Sonnet drops, then the Sonnet retry passes. The rows are `escalation ['summary missing']` and then `retry []`.
   - The issue's contract says `escalation_reasons` is non-empty whenever the model is Sonnet. The escalation row meets it, and the retry row has `retry_reason`.
   - Fix: carry the escalation's reasons onto the Sonnet retry row, or add a dated line to #3097 that narrows the contract to `kind == "escalation"`.
3. **`audio_extract.py:2360`: a meeting that stopped is labelled as failing its checks.** When a meeting stops on an API error, the collect summary says `failed_checks`. A `stopped` label would be clearer.
4. **`topic-sentiment-diarization-plan.md:654`: wrong direction in a cross-reference.** The text says `see "Pass 2 cost levers" below`, but that section is above it, at line 550.
5. **The cached prefix may never be cached.**
   - The prefix is about 1,700 tokens, and each model has a minimum cacheable length. If Haiku 5.5's minimum is longer than the prefix, `cache_write_tokens` stays 0. That is harmless and costs nothing extra.
   - Check `cache_write_tokens` on the first live run before quoting any cache saving. The doc already calls the saving negligible.
6. **`audio_extract.py:2257` (`_batch_attempt`): a succeeded result with no usage is recorded at $0.**
   - If a succeeded message came back without `usage.input_tokens`, `cost_usd` would return `None`. The report counts that as $0 (`a["cost_usd"] or 0`), and the pending file is then cleared.
   - The SDK's `Message.usage` is a required field, so this can't happen today. The interactive `_claude_attempt` has the same gap, from before this PR.
   - Fix: set `estimated` and use the worst case whenever `cost` is `None`, not only when there was an error.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | The branch is `perf/3097-pass2-cost` and the PR says `Closes #3097`. The issue has all four parts. Follow-ups are filed as #3110 (Haiku quote-check failures) and #3124 (collect rerun). |
| Conventional Commits | Pass | `perf(llm)`, `fix(llm)` and `docs(pr-3109)`, each with the co-author trailer. |
| No fabricated data | Pass | See the scans. |
| New Python in `packages/` | Pass | New subcommands of `python -m llm.gemini.audio_extract`. Nothing is added to `scripts/`. |
| dbt for transformations | N/A | No SQL. |
| Naming / Keys / Calendar years | N/A | |
| Scope label / match evidence | N/A | No UI. |
| Docs | Pass | The plan doc under `web_docs/docs/development/` is updated in the same PR. Nit 4 is a wrong cross-reference. |
| Telemetry and logging | Pass | `loguru` throughout. Batch calls write `record_llm_call` rows with `api_mode="batch"`. |
| Tests | Pass | Fakes cover the retry rule, the request shape, cache pricing, the worst case, single-meeting batch flows, and now a cap that spans two meetings across stages. |
| Shared libraries | Pass | Nothing outside `packages/llm` imports the changed functions. The `llm` package tests pass. |
| Cost rules (task) | Pass | `--cap-usd` holds on the interactive path and on every batch stage. `spent_on_disk` doesn't under-count on any path I traced (nit 6 is theoretical). The #3084 cap rules in `run_analyze` are intact. Prices come from `prices.yaml`. |

### Done when, line by line (#3097)

| Line | Met? | Evidence |
|---|---|---|
| A network drop, timeout or unreadable reply retries the same model once, at its worst case under the cap; only a failed content check escalates; tests use fakes | Yes | `next_action` and `retry_reason`; `worst_case_usd(retries=1)`; retry tests in `test_meeting_pass2.py` and `test_analyze_cli.py`. |
| The system prompt and sub-question block are a cached prefix (`cache_control`); a test asserts the request shape; cost prices cache reads and writes from `prices.yaml` | Yes | `build_system_blocks`; request-shape test (cache_control on the system block, none at the top level, transcript uncached); `cost_usd` and `cache_rates` read `prices.yaml`. |
| `analyze-batch` sends through Message Batches and collects, with the same checks, cap accounting (worst case reserved per request) and escalation rule (escalations in a second batch) | Yes | `run_analyze_batch`, `_submit_stage` and `run_collect_analyze_batch`. The whole-run cap is fixed in 9265a8d2c. Rerunning collect after a failure is #3124. |
| Escalation reasons are always recorded | Yes, for escalations | Every escalation row is filled. A Sonnet retry row can be empty (nit 2). |
| The plan doc's cost section has the new per-meeting estimate | Yes | "Pass 2 cost levers": $0.0357 before, $0.0311 interactive, $0.0156 batch per meeting. |

## Test Coverage

- **Ran locally on 9265a8d2c:**
  - `pytest packages/llm/src/llm/claude/tests packages/llm/src/llm/gemini/tests packages/llm/tests`: 1110 passed.
  - `ruff check` on the changed Python files: clean.
  - The earlier repro now passes, and the regression test fails on the code before the fix (see Blocking).
- **Not covered:**
  - No live batch run. That is correct: a paid call needs the owner's yes.
  - No test for rerunning collect after a failure (#3124).
- `dbt ls` doesn't apply: there are no dbt changes.

## Verdict

**approve-with-nits.** The blocking cap bug is fixed and covered by a regression test. The should-fix over-counts only, so it is tracked in #3124 and doesn't block the merge. The nits are optional. Merge once Backend Tests, Frontend Build and API Types pass on 9265a8d2c.
