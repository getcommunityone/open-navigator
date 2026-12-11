---
pr: 3109
branch: perf/3097-pass2-cost
title: "perf(llm): cut Pass 2 cost with a transport retry, cached prefix and Message Batches"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (read-only review agent, findings reproduced with fakes)
head_sha: 2752ce24c
verdict: request-changes
---

# PR Review: perf(llm): cut Pass 2 cost with a transport retry, cached prefix and Message Batches

## Summary

The PR adds one retry-or-escalate rule (`meeting_pass2.next_action`), a cached system prefix, cache-aware pricing from
`prices.yaml`, always-filled escalation reasons, and a Message Batches path (`analyze-batch` /
`collect-analyze-batch`). The interactive `analyze` path is sound. Its worst case covers the most attempts
`next_action` allows (Haiku, a Haiku retry, Sonnet, a Sonnet retry), and I could not find a path there that passes
`--cap-usd` or under-counts spend. The measured figures match the 60 saved reports: 60 Haiku reads cost $0.390, 17
Sonnet attempts cost $1.753, 13 of those have blank reasons, and there are 4 `RemoteProtocolError` drops. The batch path
has one blocking bug. `collect-analyze-batch` checks a follow-up batch against the spend of the follow-up meetings
alone, so the run's total can pass the cap. I reproduced it with fakes. The verdict is **request-changes** until the
follow-up stage counts the whole run against the cap.

## Scope of Change

- Files changed: 7 (+1,045 / -90, excluding this review file)
- Areas touched: packages (`llm.claude`, `llm.gemini`, `llm.usage`), web_docs
- Commits:
  - 9bd1f0976 perf(llm): cut Pass 2 cost with a transport retry, cached prefix and Message Batches (#3097)
  - 2752ce24c docs(pr-3109): auto-write rubric review [skip review] (CI bot; replaced by this file)
  - plus two merges of `origin/main`
- Range reviewed: `b8589e710..2752ce24c`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pending at review time |
| API Types | pass |
| PR conventions (linked issue) | pass |
| CodeQL | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. There are no keys, tokens or credentialed URLs in the added lines.
- **Fabricated data in a served path:** clean. Nothing in `api/` or `web_app/` changed. The cost table in the plan doc
  is replayed from the saved reports, and I re-derived its Haiku and Sonnet totals.
- **Personal data:** clean. The test fixtures are the existing ones, and no served path changed.
- **Destructive or bulky data:** clean. `_batches_dir()` creates `data/cache/claude_batches/` and deletes nothing. No
  cache files are committed.

## Strengths

- `next_action` is a single rule that both paths use, and the retry count is bounded: a second transport failure on a
  model stops the meeting. In `run_analyze`, `worst_case_usd(..., retries=1)` matches that bound exactly (at most 4
  calls).
- `cache_rates` errs high when a rate is missing: a read is priced at the input rate and a write at twice it.
  `estimate_usd` prices the prefix at `max(write, input)`. All prices come from `prices.yaml`, and the new
  `cache_write_usd_per_1m` (1.25x input) is sourced and dated.
- The batch reservation is written to `*-pending.json` before `batches.create`. Only a refusal that is not a 200
  releases it, and the create client uses `max_retries=0`, so a retried create can't queue a batch twice.
- A batch result with no outcome is counted at its worst case, not at $0.
- `recheck` keeps attempts that have no saved reply, so a dropped call's recorded failure isn't lost.

## Findings

### 🔴 Blocking (Critical)

1. **`packages/llm/src/llm/gemini/audio_extract.py:2129-2130`: a follow-up batch checks the cap against the
   follow-up meetings' spend only, so `--cap-usd` can be passed.**
   - **What's wrong.** `_submit_stage` computes `spent = spent_on_disk([i["video_id"] for i in items])`. In stage 1,
     `items` is every meeting in the run. When `run_collect_analyze_batch` (line 2362) submits stage 2, `items` holds
     only the meetings being retried or escalated. The spend of every meeting that finished in stage 1 drops out of the
     check: its Pass 1 Gemini spend and its Claude report cost. `cap_usd` is the run's cap, and stage 1 checked it over
     the whole list.
   - **How I verified it.** I wrote a repro test with fakes, not committed, at
     `/tmp/claude-1000/s/975185447060/scratchpad/3097-review/test_repro_cap.py`:
     - Two meetings. v1 already has $0.50 on disk.
     - Cap = $0.50 + two Haiku batch worst cases + $0.001, which leaves room for both Haiku requests and none for a
       Sonnet follow-up.
     - v1 passes and v2 fails a content check.
     - Collect sends v2 to Sonnet anyway. `spent_on_disk(["v1","v2"])` is **$0.5827 against a $0.5092 cap**.
     - The existing test `test_an_escalation_that_would_pass_the_cap_is_not_sent` uses a single meeting, so it can't
       catch this.
   - **The fix.**
     - Keep the full id list of the run in the manifest (every item of stage 1, `left_out` included), carry it forward
       to each stage's manifest, and pass that list to `spent_on_disk` in `_submit_stage`.
     - Add the repro above as a regression test: a two-meeting run where one finishes in stage 1 and the other's
       escalation would pass the cap.

### 🟡 Should fix (Important, non-blocking)

1. **`packages/llm/src/llm/gemini/audio_extract.py:2314-2374`: `collect-analyze-batch` can't be rerun after a crash
   partway through.**
   - **What's wrong.**
     - The manifest is written once, at the end (`manifest["collected"] = True`, line 2374). The loop before that
       settles pending files, writes reports and clears pending files for finished meetings.
     - If the collect dies after some meetings finish, for example when the stage-2 `batches.create` raises, a rerun
       reads the old manifest. `_batch_attempt` then calls `PendingRequests.load()` on a file that `clear()` already
       deleted (line 2268), and raises `FileNotFoundError`.
     - Meetings that were settled but not finished are settled twice, and a meeting can get a second report. Both
       over-count, which is the safe direction. Still, the operator can't finish the batch without editing files by
       hand.
   - **How I verified it.** I traced the code: `settled()` and `clear()` unlink the file when nothing is left, and
     `load()` reads the path without checking that it exists.
   - **The fix.** Do one of these:
     - Write the manifest after each meeting, with a per-item `collected` flag, and skip finished items on a rerun.
     - Or treat a missing pending file as already settled when the meeting has a report from this batch.

### 🔵 Nits / suggestions (Minor)

1. **`audio_extract.py:1412`: the `run_batch` pre-check is out of step with `run_analyze`.**
   - `run_batch` still counts a meeting's Claude worst case as Haiku + Sonnet, with no retries and no cache-write
     premium. `run_analyze` now needs Haiku×2 + Sonnet×2 plus the premium.
   - Near the cap, a `batch` run can transcribe a meeting and then have `analyze` refuse with exit 2. The cap still
     holds, and the transcript is kept, so nothing is lost.
   - Fix: use `worst_case_usd(..., retries=p2.RETRIES_PER_MODEL)` there.
2. **`meeting_pass2.py:701`: a Sonnet retry can have empty reasons.**
   - When Sonnet's first try drops and the retry passes, the retry row is `kind: "retry"` with
     `escalation_reasons == []`.
   - The issue's contract says that field is non-empty whenever the model is Sonnet. The escalation row before it has
     reasons, and the retry row carries `retry_reason`.
   - Either carry the escalation's reasons onto the Sonnet retry row, or add a dated line to the issue narrowing the
     contract to `kind == "escalation"`.
3. **`audio_extract.py:2357`: a stopped meeting is labelled as a failed check.** When a meeting stops on an API error
   (`stop`), the collect summary still labels it `failed_checks`. A `stopped` label would be clearer.
4. **`topic-sentiment-diarization-plan.md:654`: wrong direction in a cross-reference.** The text says
   `see "Pass 2 cost levers" below`, but that section is above, at around line 550.
5. **The cached prefix may never be cached.**
   - The prefix is about 1,700 tokens. Minimum cacheable lengths depend on the model, and the claude-api skill lists
     4,096 for Haiku 4.5. If Haiku 5.5's minimum is above the prefix size, the marker does nothing:
     `cache_creation_input_tokens` stays 0, which is harmless and costs nothing extra.
   - Worth checking `cache_write_tokens` on the first live run before quoting any cache saving. The doc already calls
     the saving negligible.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | The branch is `perf/3097-pass2-cost` and the PR says `Closes #3097`. The issue has all four parts. The follow-up is filed as #3110 (action-item). |
| Conventional Commits | Pass | `perf(llm): …` with the co-author trailer. |
| No fabricated data | Pass | See the scans. |
| New Python in `packages/` | Pass | New subcommands of `python -m llm.gemini.audio_extract`. Nothing added to `scripts/`. |
| dbt for transformations | N/A | No SQL. |
| Naming / Keys / Calendar years | N/A | |
| Scope label / match evidence | N/A | No UI. |
| Docs | Pass | The plan doc under `web_docs/docs/development/` is updated in the same PR. One cross-reference is wrong (nit 4). Its claim that a follow-up which would pass the cap is not sent only holds per meeting until the blocking finding is fixed. |
| Telemetry and logging | Pass | `loguru` throughout. Batch calls write `record_llm_call` usage rows with `api_mode="batch"`. |
| Tests | Partial | The retry rule, request shape, cache pricing, worst case and the single-meeting batch flows are tested with fakes. No test covers a cap that spans several meetings across stages, which is the blocking gap. |
| Shared libraries | Pass | I found no importers of the changed functions outside `packages/llm`. The `llm` package tests pass. |
| Cost rules (task) | **Fail** | `--cap-usd` can be passed in `collect-analyze-batch` (blocking 1). `spent_on_disk` never under-counts on any path I traced. The #3084 cap rules in `run_analyze` are intact. |

## Test Coverage

- **Ran locally:**
  - `pytest packages/llm/src/llm/claude/tests packages/llm/src/llm/gemini/tests packages/llm/tests` gave 1109
    passed.
  - `ruff check` on the changed Python files: clean.
- **Repro (not committed):** `/tmp/claude-1000/s/975185447060/scratchpad/3097-review/test_repro_cap.py` fails on this
  head (spend $0.5827 against a $0.5092 cap).
- **Measurement check:** I replayed the latest non-recheck report of each of the 60 meetings in
  `~/projects/on-3042/data/cache/gemini_audio/`:
  - Haiku: 60 attempts, $0.390.
  - Sonnet: 17 attempts, $1.753, of which 13 have blank reasons.
  - 4 `RemoteProtocolError` drops (JoENvsJUDn8, WUwS3U_SuVI, bZnmYjTVeak, weQsRvG1wrA).
- **Not covered:**
  - No live batch run: correctly so, since a paid call needs the owner's yes.
  - No rerun-after-crash test for collect (should-fix 1).
- `dbt ls` doesn't apply: no dbt changes.

## Verdict

**request-changes.** Fix blocking 1 first: count the whole run's spend when a follow-up batch is checked against
`--cap-usd`, and add the multi-meeting regression test. Should-fix 1 can land with it or as an action-item. The nits
are optional. The interactive path, the pricing and the escalation-reason changes are ready as they are.

## Fixes (2026-12-10)

- **Blocking 1 (verified, fixed).** `_submit_stage` now takes `run_video_ids` and checks `spent_on_disk` over the whole
  run, not just the meetings in the current stage. The manifest stores `run_video_ids` and `collect-analyze-batch`
  passes it on to every follow-up stage (older manifests fall back to their own items). Regression test
  `test_a_follow_up_batch_counts_the_whole_runs_spend_against_the_cap` (two meetings, v1 with $0.50 on disk, v2
  escalating) fails without the fix and passes with it. `llm/claude/tests`: 83 passed.
