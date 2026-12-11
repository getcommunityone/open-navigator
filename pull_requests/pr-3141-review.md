---
pr: 3141
branch: perf/3098-gemini-batch-submit-collect
title: "perf(llm): Gemini Pass 1 through the Batch API, submit and collect (#3098)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (agent /pr-review, second pass after fix commit c3d238c58)
head_sha: c3d238c587d044a16ac6b845ac9c88401a9723c6
verdict: request-changes
---

# PR Review: perf(llm): Gemini Pass 1 through the Batch API, submit and collect (#3098)

## Summary
The PR adds `llm.gemini.audio_batch`, which `python -m llm.gemini.audio_extract submit` and `collect` call. It sends
Pass 1 slices through the Gemini Batch API with the same prompt (`transcribe_prompt`, now shared), 30-minute slices and
slice reuse as `transcribe`. Each slice's worst case is reserved before the job exists. Prices come only from
`prices.yaml`, and the tests use fakes. Commit c3d238c58 fixes both blocking findings of the first review: duplicate
meetings are dropped, and a slice over its worst case now fails `collect` and blocks `submit`.

Working through the cost paths again, I found two more ways around the cap, both reproduced with fakes:
- The new submit block looks at a slice's **total** cost. Unused output headroom hides an input-token rate up to about
  2.4 times the reserved one, so the block doesn't fire. The next job then reserves at the low rate.
- A reply with no usage block is counted as $0, so `spent_on_disk` under-counts. The same reply also skips the new
  block.

Both fixes are a few lines in `collect_lines`. Verdict: **request-changes**.

## Scope of Change
- Files changed: 4 (+716 / -10), not counting this review file
- Areas touched: packages (`llm`), web_docs
- Commits:
  - 0aaeb7266 perf(llm): Gemini Pass 1 through the Batch API, submit and collect (#3098)
  - 204e5a37b Merge remote-tracking branch 'origin/main' into perf/3098-gemini-batch-submit-collect
  - 3e4afb0e7 docs(pr-3141): auto-write rubric review [skip review] (CI bot)
  - 533221681 docs(pr-3141): rubric review, request changes on batch cost paths
  - c3d238c58 fix(llm): batch submit dedupes meetings and refuses after a slice passes its worst case (#3098)
- Range reviewed: `ea1353607..c3d238c58`. The branch is level with `origin/main` (no new main commits).

## CI Status (on c3d238c58)
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pending when this review was written |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL (actions, js-ts, python) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The key is read by name (`GEMINI_API_KEY_1`) through `ae._api_keys()`. No value appears in the
  diff.
- **Fabricated data in a served path:** clean. Nothing changes in `api/` or `web_app/`. The plan doc's figures ($6.76
  interactive, $3.38 batch, 199 slices) match the first review's recount from the saved replies under `on-3042`.
- **Personal data:** clean. The fixtures name only a public place (Athens, AL).
- **Destructive or bulky data changes:** clean. Nothing deletes `data/cache/`, and no cache files are committed.

## Strengths
- **Prices come only from `prices.yaml`.** The `gemini-3.1-flash-lite` batch row (0.125 / 0.25 audio / 0.75, sourced,
  read 2026-12-10) is exactly half the interactive one. `gemini_rates("batch")` raises when that row is missing, and a
  test covers it.
- **Saves and settles happen in the right order.** Reservations are written before `create_job`. A reply is saved
  before its reservation is settled. An empty reply that was still billed keeps its usage in `-ended.json`. A job that
  ends without results keeps its reservations.
- **Create failures are handled.** A 4xx releases the reservations. Any other error keeps them.
- **The first review's fixes hold:**
  - `dedupe_meetings` runs in both `run_submit` and `plan_requests`.
  - `collect` exits 5, and `submit` refuses with exit 5 while a manifest at the current token rate has an over-worst
    slice.
  - Both fixes are tested.
- **Collect can run twice.** Reply ids are stable and `spent_on_disk` de-duplicates by id.
- **The worst case covers the prompt.** It uses the prompt's UTF-8 byte length when that is above
  `SLICE_PROMPT_TOKENS_MAX`, which bounds the prompt's tokens from above.
- **Per-slice cost implies the cap.** Each meeting goes in only if the sum of its worst cases fits. So if every slice
  costs no more than its worst case, the job stays under `--cap-usd`. The per-slice check is the right invariant, and
  the findings below are about what it measures.

## Findings

### 🔴 Blocking (Critical)

1. **The submit block measures total slice cost, so a too-low input-token rate gets through and the next job can pass
   `--cap-usd`.** `packages/llm/src/llm/gemini/audio_batch.py:356, 363-368` (the check) and `:154-171` (the block
   that reads it).
   - **Why it matters:**
     - The worst case is the reserved input (`(end-start) × VIDEO_TOKENS_PER_SECOND` + prompt) plus the full output
       cap. It holds for any output only while the input rate holds.
     - Real slices write about 8.5k of the 32,768 output tokens (median, 199 slices). That leaves about $0.018 of
       output headroom per slice.
     - So an input rate up to about 2.4 times 29 tokens a second costs less than the worst case in total. The slice is
       marked `saved`, `collect` exits 0, and `submit` is not blocked.
   - **Why the rate is likely to differ:**
     - 29 tokens a second was measured on the Interactions API (`processing: static`).
     - The batch request uses the `generateContent` path (`file_data` plus `video_metadata`). That path's
       documentation counts audio at about 32 tokens a second, plus frame tokens.
   - **Path:**
     1. The verification run comes back at 45 tokens a second with ordinary output, and nothing is flagged.
     2. The owner submits the 60-meeting list. Every slice is reserved at $0.0379.
     3. One dense slice writes to its output cap and costs $0.0449, and the cap is passed.
   - **Verified with fakes:** a scratch test, not committed. Submit vidB, then collect a reply with 45 tokens a second
     and 8,500 output tokens. `collect` returns 0 and `over_worst_case_jobs()` is `[]`. The same input with 32,768
     output tokens costs $0.04485, against a reserved worst case of $0.03788.
   - **Fix:**
     - In `collect_lines`, also mark the slice `saved_over_worst_case` (or a new `saved_over_input_rate` that
       `over_worst_case_jobs` also reads) when `usage["total_input_tokens"]` is above the reserved input. The reserved
       input is `(end - start) * manifest["video_tokens_per_second"] + max(prompt bytes, SLICE_PROMPT_TOKENS_MAX)`,
       and the manifest can store it per slice at submit.
     - Add a test with 45 tokens a second and ordinary output that expects exit 5 and a blocked submit.

2. **A saved reply with no usage block counts as $0. `spent_on_disk` under-counts, and the reply also skips the new
   block.** `audio_batch.py:89-109` (`normalize_usage` returns zeros), `:356-368`.
   - **What happens:**
     - When the result line has text but no `usageMetadata`, the reply is saved with zero usage and its reservation is
       settled.
     - `spent_on_disk` then prices that slice at $0.
     - The cost is 0, so it is never over the worst case and the block from 🔴 1 can't fire either.
   - **Why this is now blocking:**
     - The first review rated it 🟡. But no batch result line has come back from the real service yet, and the cost
       rule is that `spent_on_disk` never under-counts.
     - With 🔴 1 fixed, this is the only remaining way for a billed slice to drop out of the count.
   - **Verified with fakes:** a scratch test, not committed. Collect a valid reply with `usageMetadata` removed.
     `collect` returns 0, the meeting is stitched, and `spent_on_disk(["vidB"])` is `0.0`.
   - **Fix:**
     - When `text is not None` and `usage["total_input_tokens"] == 0`, keep the slice counted at its worst case. Either
       leave the pending file unsettled, or settle with `paid_usd=info["worst_usd"]`. Note that `paid_usd` is cleared
       only by a Pass 2 report, so choose deliberately.
     - Mark it `saved_without_usage` so `collect` exits non-zero, log an error, and add a test.

### 🟡 Should fix (Important, non-blocking)

1. **`Closes #3098` would close the issue with 2 of its 3 Done-when lines still open.** PR body.
   - Lines 2 (the verification run) and 3 (`batch` switching to submit and collect by default) wait on the owner.
   - AGENTS.md says to use `Refs #<issue>` for one part of a larger issue.
   - The fix commit left this unchanged.
   - **Fix:** change the body to `Refs #3098`.

2. **A second `submit` while a job is in flight sends the same slices again.** `audio_batch.py:196`.
   - `plan_requests` skips a slice only when `saved_slice` finds a reply. A slice that has an outstanding
     `*-batch-pending.json` is planned and sent again.
   - The cost is counted (both reservations are on disk), so the cap holds. But a batch job can take up to 24 hours,
     and re-running submit to check whether it went through pays twice.
   - **Verified with fakes:** two `submit` calls for vidB, with no collect between them, created 2 jobs.
   - **Fix:** skip, and log, any slice whose `transcribe-*-<start>-batch-pending.json` still shows `requests > 0`, the
     way `batch_backlog` keeps in-flight videos spoken for (`is_in_flight`).

3. **The verification run as written can't show whether `start_offset` and `end_offset` are honoured.**
   `web_docs/docs/development/topic-sentiment-diarization-plan.md:509`.
   - "One slice per meeting" on meetings of 30 minutes or less gives the same bill whether the offsets are applied or
     not.
   - If batch ignores them, every slice of a multi-slice meeting is billed for the whole video. A 100-minute meeting
     would then cost about $0.05 a slice against $0.0379 reserved, so the first full job would pass the cap.
   - **Fix:** say the run uses meetings longer than 30 minutes, with `minutes: 30` in the list so only the first slice
     goes. Also check that the reported video tokens come to about 1,800 × the token rate, not the whole video.

### 🔵 Nits / suggestions (Minor)

1. **Any increase to the constant lifts the submit block.** `over_worst_case_jobs` (`:169`) clears once
   `VIDEO_TOKENS_PER_SECOND` is above the job's stored rate, even by 1. Store the observed rate (input tokens ÷ slice
   seconds) in the manifest and require the constant to reach it.
2. **The job name is lost if the process crashes between `create_job` and the manifest write.**
   `run_submit:269-301`. The reservations stay counted, which is safe, but nothing can collect the job. Write the
   manifest (with `job_name: null`) before `create_job` and fill the name in afterwards.
3. **Kept reservations have no clearing command.** Nothing clears them after a job ends without results or a key is
   missing, short of deleting files by hand. A `release --job <id>` step, run after checking the console, would help.
   (Carried from the first review.)
4. **The all-reused case doesn't stitch.** When every slice is already saved, `submit` exits 2 and writes no stitched
   transcript. A hint to run `restitch` would help. (Carried from the first review.)

## Done-when check (#3098)
| Line | Status |
|---|---|
| 1. `submit` and `collect` send Pass 1 through the Batch API with the same slices, prompt, slice reuse, `spent_on_disk` accounting (batch rate from `prices.yaml`) and cap rule as `transcribe`, with fake-only tests | Mostly. The slices, prompt, reuse and price source match. The cap rule doesn't fully match `transcribe` yet (🔴 1, 🔴 2). |
| 2. Verification run of 2 meetings (at most $0.20, owner's yes), with the result recorded in the issue and the plan doc | Not done: waiting on the owner. As written it can't test the offsets (🟡 3). |
| 3. `batch` uses submit and collect by default if YouTube input is accepted | Not done: depends on line 2. |

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Partly | The branch name is right and the issue has all four parts. The body should say `Refs`, not `Closes` (🟡 1). |
| Conventional Commits | Pass | `perf(llm)` and `fix(llm)` commits carry the co-author trailer. The merge commit has git's default message. |
| No fabricated data | Pass | The figures trace to saved replies. |
| New Python in `packages/` | Pass | `llm.gemini.audio_batch`, run through `python -m llm.gemini.audio_extract`. Nothing in `scripts/`. |
| dbt for transformations | N/A | |
| Naming / Keys / Calendar years | N/A | No models. |
| Scope label / match evidence | N/A | No UI. |
| Docs | Pass | Plan doc section 4c, under `web_docs/docs/development/`. |
| Telemetry and logging | Pass | `loguru`, plus a `record_llm_call` row per slice with `api_mode="batch"`. |
| Tests | Partly | 13 fake-only tests. The paths in 🔴 1, 🔴 2 and 🟡 2 have no test. |
| Shared libraries | Pass | Ran the `llm` package tests (below). |
| Paid compute (AGENTS.md) | Pass | No API was called. The verification run waits on the owner's yes. |

## Test Coverage
- **Run locally on c3d238c58** (fakes only, `TEST_PG_DSN` unset; worktree code put first on `PYTHONPATH`, run with
  main's venv):
  - `pytest packages/llm/src/llm/gemini/tests packages/llm/tests`: 1073 passed.
  - `ruff check` on `audio_batch.py`, `audio_extract.py` and `test_audio_batch.py`: clean.
- **Reproductions:** three scratch tests (fakes only, not committed) confirmed 🔴 1, 🔴 2 and 🟡 2. Their numbers are
  in each finding.
- **Not covered:** how the real Batch API handles YouTube `file_data` with `video_metadata` (whether it accepts it,
  how it tokenises it, whether it honours the offsets). That waits on the owner-approved run.
- **Not run:** a local `web_docs` build. CI's Documentation Build passed.

## Verdict
**request-changes.** Before merge:
1. Flag a slice whose reported input tokens are above its reserved input, so `collect` exits non-zero and `submit` is
   blocked even when the total cost is under the worst case. Add a test (🔴 1).
2. Keep a reply with no usage block counted at its worst case and flag it. Add a test (🔴 2).
3. Change `Closes #3098` to `Refs #3098` (🟡 1).

Worth doing in the same pass: skip slices that have an outstanding batch reservation (🟡 2), and make the verification
run send the first 30 minutes of longer meetings so it tests the offsets (🟡 3). Once these are in and Backend Tests is
green, the PR can merge. The verification run still waits on the owner's yes.

## Fixes (2026-12-10)

Both blocking findings reproduced with fakes, then fixed in `audio_batch.py`:

- Input-rate hole: each manifest slice now stores `reserved_input_tokens` (slice seconds x `VIDEO_TOKENS_PER_SECOND` plus the prompt allowance; older manifests rebuild it from their saved rate). `collect_lines` marks a slice whose reported `total_input_tokens` is above it as `saved_over_worst_case`, whatever its total cost, so collect exits 5 and `over_worst_case_jobs()` blocks submit. Test: `test_input_rate_over_reserved_is_flagged_even_with_small_output` (45 tok/s, ordinary output).
- Missing usage: a saved reply with no `usageMetadata` is no longer settled. Its reservation stays, so `spent_on_disk` counts the slice at its worst case; the result is `saved_no_usage` and collect exits 6. Test: `test_a_reply_with_no_usage_stays_counted_at_its_worst_case`.

`audio_extract.py` untouched; cap rules unchanged. `test_audio_batch.py`: 15 passed.
