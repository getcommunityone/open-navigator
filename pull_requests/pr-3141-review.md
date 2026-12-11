---
pr: 3141
branch: perf/3098-gemini-batch-submit-collect
title: "perf(llm): Gemini Pass 1 through the Batch API, submit and collect (#3098)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (agent /pr-review; replaces the automated github-actions review)
head_sha: 204e5a37bf2d1d2a974dc68a8b2d6e2a0f90d91a
verdict: request-changes
---

# PR Review: perf(llm): Gemini Pass 1 through the Batch API, submit and collect (#3098)

## Summary
The PR adds `llm.gemini.audio_batch` with `submit` and `collect` subcommands on `llm.gemini.audio_extract`. They send
Pass 1 slices through the Gemini Batch API with the same prompt (the new shared `transcribe_prompt`), the same
30-minute slices and the same slice reuse as `transcribe`. Each slice is reserved at the batch-rate worst case before
the job exists. Collected replies are saved as `transcribe-*-raw.json` with `api_mode: batch`, and `spent_on_disk`
prices them at the batch rate. Prices come from `prices.yaml`, and the tests use fakes only.

The code is careful, the tests pass and the measured numbers reproduce. But I could build three paths that break the
cost rules, all reproduced with fakes. Two of them are blocking:
- A meeting list that names the same video twice reserves one slice but sends and bills two, and `spent_on_disk`
  then counts one.
- After a collect finds a slice over its worst case, the next `submit` still goes ahead at the same worst case that
  was too low, so `--cap-usd` can be passed. `transcribe` stops in that case.

Also, 2 of the 3 Done-when lines wait on the owner's verification run, so `Closes #3098` would close the issue early.

Verdict: **request-changes**. The fixes are small.

## Scope of Change
- Files changed: 4 (+641 / -10), plus this review file
- Areas touched: packages (`llm`), web_docs
- Commits:
  - 0aaeb7266 perf(llm): Gemini Pass 1 through the Batch API, submit and collect (#3098)
  - 204e5a37b Merge remote-tracking branch 'origin/main' into perf/3098-gemini-batch-submit-collect
  - 3e4afb0e7 docs(pr-3141): auto-write rubric review [skip review] (CI bot; overwritten by this file)
- Range reviewed: `ea1353607..204e5a37b`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pending when this review was written |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL (actions, js-ts, python) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No key, token, password or credentialed URL in the diff. The key is read by name
  (`GEMINI_API_KEY_1`) through `llm.gemini.keys`.
- **Fabricated data in a served path:** clean. Nothing changes in `api/` or `web_app/`. The cost figures in the plan
  doc and PR body ($6.762 interactive, $3.381 batch, 199 slices) were recomputed from the saved replies under
  `on-3042` and match.
- **Personal data:** clean. The test fixtures name a public place (Athens, AL) only.
- **Destructive or bulky data changes:** clean. Nothing deletes `data/cache/`, and no cache files are committed.

## Strengths
- Prices come only from `prices.yaml`:
  - `gemini_rates("batch")` raises when the batch entry is missing or unsourced, and a test covers this.
  - The batch rates in `prices.yaml` (0.125 / 0.25 audio / 0.75) are exactly half the interactive ones.
- The order of saves and settles is right:
  - Each reservation is written before `create_job`.
  - A reply is saved before its reservation is settled, so a crash in between counts twice, never zero.
  - An answered-but-empty slice keeps its usage in `-ended.json`.
  - A job that ends without results keeps its reservations.
- A 4xx on create releases the reservations. Any other failure keeps them.
- Collect is idempotent. A rerun writes the same reply id, and `spent_on_disk` de-duplicates by id (tested).
- `transcribe_prompt` and `youtube_url` are shared with `run_transcribe`, so the prompt cannot drift between the two
  paths.
- The measured worst case is right: 1800 s × 29 + 1,000 prompt tokens at $0.25/M, plus 32,768 output at $0.75/M,
  is $0.0379 a slice at the batch rate.

## Findings

### 🔴 Blocking (Critical)

1. **A video listed twice is billed twice but reserved and counted once (`spent_on_disk` under-counts).**
   `packages/llm/src/llm/gemini/audio_batch.py:136-137, 155-182, 216-220, 308`.
   - **What happens:**
     - `plan_requests` doesn't de-duplicate `meetings`, so a list with the same `video_id` twice plans both copies'
       slices. `committed` counts both.
     - Both copies get the same `_pending_path(video_id, job_stamp, start)`. Each `PendingRequests` starts at 0 and
       writes `requests: 1` to the same file, so disk holds one reservation for two billable requests.
     - The JSONL holds two requests with the same `key`.
     - On collect, the second result line is skipped (`key in results`), so only one reply is saved.
   - **Result:** two requests are billed and `spent_on_disk` counts one. Every later run's cap then starts too low.
   - **Verified:** a fake-only test (scratch, not committed) submits `[vidB, vidB]`. It shows 2 requests sent, $0.0379
     reserved (one worst case), and after collect `spent_on_disk` = $0.0195 while about $0.039 was billed.
   - **How it differs from `transcribe`:** `run_batch` reruns a duplicate interactively and reuses the saved slice,
     so it pays once. The batch path sends both copies at once, so the gap is new here.
   - **Fix:** de-duplicate `meetings` by `video_id` in `run_submit` / `plan_requests`, keeping the first and logging
     the rest. Or refuse a list with duplicates. Add a test.

2. **After a slice comes back over its worst case, the next `submit` still runs at the same too-low worst case, so
   `--cap-usd` can be passed.** `audio_batch.py:320-325` (collect only logs it), `audio_batch.py:186-191` (submit
   doesn't check).
   - **Why it matters:**
     - `run_transcribe` stops the run after a slice over its worst case, because "the later reservations would be too
       low for the cap to hold" (docstring, `audio_extract.py`).
     - A batch can't stop mid-job. Every slice is reserved at `VIDEO_TOKENS_PER_SECOND = 29`, a figure measured on the
       Interactions API (`processing: static`). The batch request takes the `generateContent` path (`file_data` plus
       `video_metadata`), whose tokenisation has never been measured. That is exactly what the verification run is
       for.
   - **Today:**
     - When a collected slice costs more than its worst case, collect marks it `saved_over_worst_case`, logs an
       error and still exits 0.
     - The next `submit` reserves every slice at the same worst case that just proved too low.
   - **Concrete path:** the verification run comes back at, say, 100 tokens/s. The operator then submits the 60-meeting
     list with `--cap-usd 5`. All slices are reserved at the 29 tokens/s worst case, and the real bill passes $5.
   - **Verified with fakes:** a collect with 100 video tokens/s returns 0 with `saved_over_worst_case`, and a second
     `submit` is accepted.
   - **Fix:**
     - `collect` exits non-zero when any slice is over its worst case.
     - `submit` refuses while any manifest in `jobs_dir()` holds a `saved_over_worst_case` result, until
       `VIDEO_TOKENS_PER_SECOND` is raised. The refusal names the manifest and says to raise
       `VIDEO_TOKENS_PER_SECOND`.
     - The plan doc says the verification run sends one slice per meeting (`minutes` ≤ 30). That bounds the first
       exposure to 2 slices if the batch path bills more tokens than the Interactions API.
     - Qualify "`--cap-usd` is never exceeded" in the PR body and docstring: it holds only while
       `VIDEO_TOKENS_PER_SECOND` bounds the batch path.

### 🟡 Should fix (Important, non-blocking)

1. **`Closes #3098` would close the issue with 2 of its 3 Done-when lines open.** PR body.
   - Done when lines 2 and 3 are not done:
     - the verification run, with its result recorded in the issue and the plan doc;
     - `batch` uses submit and collect by default if YouTube input is accepted.
   - The PR itself says both wait on the owner.
   - AGENTS.md says to use `Refs #<issue>` for one part of a larger issue.
   - **Fix:** change the body to `Refs #3098`. Or open a follow-up issue for the verification run and the
     `batch`-default switch, and add a dated line to #3098 that links it.

2. **A saved reply with no `usageMetadata` settles its reservation and counts $0.** `audio_batch.py:89-109, 312-318`.
   - **What happens:**
     - `normalize_usage` returns zeros when the response has no usage block.
     - The reply is saved, `_settle` drops the reservation, and `spent_on_disk` prices the slice at $0.
   - **Verified with fakes:** after collecting a result line with text but no `usageMetadata`, `spent_on_disk` = 0.0.
   - **Context:** the batch result shape has never met the real API, and a cap never guesses low.
   - **Fix:** when a reply has text but `total_input_tokens == 0`, settle with `paid_usd=info["worst_usd"]` so the
     worst case stays counted, or leave the reservation in place. Log it, and add a test.

### 🔵 Nits / suggestions (Minor)

1. **No command clears kept reservations.** `audio_batch.py:371-378, 351-352`.
   - Reservations stay counted after:
     - a job ends without results ("check the usage in the Google console before clearing them");
     - a key is missing from a succeeded job's results.
   - Once the manifest is `collected`, nothing clears them except deleting files by hand. That errs high, which is
     safe.
   - A `release --job <id>` step, which the owner runs after checking the console, would avoid hand edits.

2. **The all-reused case doesn't stitch.** When every slice of every meeting is already saved, `submit` exits 2
   ("Nothing to send") and no stitched transcript is written. `restitch` covers it, but a one-line hint in the log
   would help.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Partly | The branch `perf/3098-...` is fine, and the issue has all four parts. `Closes` should be `Refs` while Done-when lines 2-3 are open (🟡 1). |
| Conventional Commits | Pass | `perf(llm): ...` with a co-author trailer. The merge commit is git's default. |
| No fabricated data | Pass | The figures were recomputed from the saved replies and match. |
| New Python in `packages/` | Pass | `llm.gemini.audio_batch`, reached as `python -m llm.gemini.audio_extract submit/collect`. Nothing in `scripts/`. |
| dbt for transformations | N/A | No SQL. |
| Naming | N/A | |
| Keys | N/A | No served models. |
| Calendar years | N/A | |
| Scope label matches filter | N/A | |
| Match evidence on filtered tiles | N/A | |
| Docs | Pass | Plan doc section 4c updated, under `web_docs/docs/development/`. |
| Telemetry and logging | Pass | `loguru`, plus a `record_llm_call` row per slice with `api_mode="batch"`. |
| Tests | Partly | 11 fake-only tests. The duplicate-video, over-worst-then-submit and no-usage paths are untested (🔴 1-2, 🟡 2). |
| Shared libraries | Pass | The llm package's tests and its dependents' were run (below). |
| Paid compute (AGENTS.md) | Pass | No API call was made. The verification run waits on the owner's yes. |

## Test Coverage
- **Run locally on the head `204e5a37b`** (fakes only, `TEST_PG_DSN` unset):
  - `pytest packages/llm/src/llm/gemini/tests packages/llm/src/llm/claude/tests packages/llm/tests`: 1154 passed.
  - `test_audio_batch.py` alone: 11 passed.
  - `ruff check` on the three changed Python files: clean.
- **Reproductions:** three scratch tests (fakes, not committed) confirmed 🔴 1, 🔴 2 and 🟡 2.
- **Measured numbers:** recomputed from the saved replies under `on-3042`: 199 slices, $6.762 interactive and $3.381
  batch, matching the PR.
- **Not covered:** whether the real Batch API accepts a YouTube `file_data` URI with `video_metadata`, and what it
  bills. That waits on the owner-approved verification run.
- **Not run:** `web_docs` build locally. CI's Documentation Build passed.

## Verdict
**request-changes.** Before merge:
1. De-duplicate the meeting list in `submit`, with a test (🔴 1).
2. Make `collect` exit non-zero on a slice over its worst case. Make `submit` refuse while any manifest has
   `saved_over_worst_case`. Say in the plan doc that the verification run sends one slice per meeting. Add tests
   (🔴 2).
3. Change `Closes #3098` to `Refs #3098`, or split the verification run into a follow-up issue (🟡 1).

Also worth doing in the same pass: keep the worst case counted for a reply with no usage block (🟡 2). Once these are
in and Backend Tests is green, the PR can merge. The verification run still waits on the owner's yes.

## Fixes (2026-12-10)

- 🔴 1, duplicate `video_id`: confirmed with fakes (two slices on one key and one pending file). `dedupe_meetings` now
  keeps the first entry in `run_submit` and `plan_requests`, with a warning. Test:
  `test_a_duplicate_video_id_is_sent_and_reserved_once`.
- 🔴 2, over-worst-case slice: confirmed. `collect` now exits 5 when any slice is `saved_over_worst_case`. The manifest
  records `video_tokens_per_second`, and `submit` exits 5 while any manifest holds such a slice at a rate at or above
  the code's current `VIDEO_TOKENS_PER_SECOND` (raising the rate lifts it). The plan doc says the verification run sends
  one slice per meeting and qualifies the cap claim. Test:
  `test_a_slice_over_its_worst_case_fails_collect_and_blocks_submit`.
- Not changed here: 🟡 1 (`Refs #3098` in the PR body) and 🟡 2 (reply with no usage block).
- Checks: `pytest packages/llm/src/llm/gemini/tests packages/llm/tests` 1073 passed; ruff clean.
