---
pr: 3141
branch: perf/3098-gemini-batch-submit-collect
title: "perf(llm): Gemini Pass 1 through the Batch API, submit and collect (#3098)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (agent /pr-review, fourth pass after fix commit 667d59313)
head_sha: 667d593134b162662cedfbe2317fdb9d5c945149
verdict: approve-with-nits
---

# PR Review: perf(llm): Gemini Pass 1 through the Batch API, submit and collect (#3098)

## Summary
The PR adds `llm.gemini.audio_batch`, which `python -m llm.gemini.audio_extract submit` and `collect` call. These
commands send Pass 1 slices through the Gemini Batch API with the same prompt (`transcribe_prompt`, now shared),
30-minute slices and slice reuse as `transcribe`. Each slice's worst case at the batch rate is reserved on disk before
the job exists, and prices come only from `prices.yaml`.

Commit 1d0763ce8 fixes both blocking findings of the second review, and I checked both with fakes:
- A slice whose input tokens pass its reserved input is flagged, even when its total cost is under the worst case.
- A saved reply with no usage keeps its reservation.

The same missing-usage hole is still open in the failure branch. A response that comes back with no text and no
`usageMetadata` (for example a `MAX_TOKENS` stop whose only parts are thoughts) is settled at $0, so `spent_on_disk`
under-counts a slice that was billed. I reproduced this with fakes. It breaks the rule that `spent_on_disk` never
under-counts, so the verdict is **request-changes**. The fix is a few lines.

## Scope of Change
- Files changed: 4 (+780 / -10), not counting this review file
- Areas touched: packages (`llm`), web_docs
- Commits:
  - 0aaeb7266 perf(llm): Gemini Pass 1 through the Batch API, submit and collect (#3098)
  - 204e5a37b Merge remote-tracking branch 'origin/main' into perf/3098-gemini-batch-submit-collect
  - 3e4afb0e7 docs(pr-3141): auto-write rubric review [skip review] (CI bot)
  - 533221681 docs(pr-3141): rubric review, request changes on batch cost paths
  - c3d238c58 fix(llm): batch submit dedupes meetings and refuses after a slice passes its worst case (#3098)
  - 229eb841c docs(pr-3141): second review, request changes on input-rate and missing-usage cost paths
  - 1d0763ce8 fix(llm): batch collect flags input over the reserved rate and keeps no-usage replies at worst case (#3098)
- Range reviewed: `ea1353607..1d0763ce8`. The merge base is the current `origin/main` head.

## CI Status (on 1d0763ce8)
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pending when this review was written |
| API Types (OpenAPI -> TypeScript) | pending when this review was written |
| PR conventions (linked issue) | pass |
| CodeQL | actions and js-ts pass, python pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The key is read by name (`GEMINI_API_KEY_1`) through `ae._api_keys()`, and no key value appears
  in the diff.
- **Fabricated data in a served path:** clean. Nothing changes in `api/` or `web_app/`. The plan doc's figures ($6.76
  interactive, $3.38 batch, 199 slices) match the recount the first review made from the saved replies under
  `on-3042`.
- **Personal data:** clean. The fixtures name only a public place (Athens, AL).
- **Destructive or bulky data changes:** clean. Nothing deletes `data/cache/`, and no cache files are committed.

## Strengths
- **Prices come only from `prices.yaml`.**
  - The `gemini-3.1-flash-lite` batch row (0.125 / 0.25 audio / 0.75, source and read date 2026-12-10) is exactly half
    the interactive row. A test checks this.
  - `gemini_rates("batch")` raises when the row is missing, and `run_submit` calls it first. A test covers this.
  - `audio_batch.py` contains no price literal.
- **The second review's fixes hold:**
  - `reserved_input_tokens` is stored per slice at submit. `collect_lines` marks a slice whose
    `total_input_tokens` is above it as `saved_over_worst_case` (`audio_batch.py:383-388`), and that blocks submit.
  - A text reply with no usage is not settled (`:373-379`), so `spent_on_disk` counts it at its worst case. `collect`
    exits 6.
  - Both fixes have tests.
- **Older manifests are handled safely.** For a manifest written before the input check, the reserved input is
  rebuilt with `SLICE_PROMPT_TOKENS_MAX` and no prompt-bytes term. That can only flag more often, never less.
- **Saves and settles happen in the right order.**
  - Reservations are written before `create_job`, and a reply is saved before its reservation is settled.
  - A 4xx refusal on create releases the reservations. Any other error keeps them.
  - A job that ends without results keeps its reservations.
  - Running collect twice neither pays nor counts twice: reply ids are stable and `spent_on_disk` de-duplicates by id.
- **Same request as `transcribe`.** The generation config (`max_output_tokens` only) and the fps and offsets match the
  interactive body, so the batch and interactive worst cases describe the same request.

## Findings

### 🔴 Blocking (Critical)

1. **An empty response with no usage block is settled at $0, so `spent_on_disk` under-counts a billed slice.**
   `packages/llm/src/llm/gemini/audio_batch.py:397-404`.
   - **What happens:**
     - `bb.parse_result_line` returns `text=None` with the `response` attached when a response has no non-thought
       text (`batch_backlog.py:151-153`).
     - The `else` branch writes `-ended.json` only when `usage["total_input_tokens"]` is non-zero. Then it calls
       `_settle` in every case, so the reservation goes even when nothing priced the request.
     - The code comment says "an errored request is not billed". That holds for a request-level `error` row, where
       `response` is `None`. It doesn't hold for a response that ran to `MAX_TOKENS` or was stopped for safety: that
       response was generated and billed.
   - **Why it's blocking:** this is the same missing-usage case the second review found (🔴 2), now in the failure
     branch. Commit 1d0763ce8 closed it only for replies that carry text. The cost rule is that `spent_on_disk` never
     under-counts, and no batch result line has come back from the real service yet.
   - **Verified with fakes** (a scratch test, not committed):
     1. Submit vidB.
     2. Collect the line `{"key": "vidB:0", "response": {"candidates": [{"content": {"parts": []}, "finishReason": "MAX_TOKENS"}]}}`.
     3. `collect` returns 0, the result is `failed: empty response (MAX_TOKENS)`, and `spent_on_disk(["vidB"])` is
        `0.0`. The reserved worst case was $0.0379.
   - **Fix:**
     - In the `else` branch, settle only when `response is None` (a request-level error) or when the usage was saved
       to `-ended.json`.
     - When a response came back with no input tokens, keep the reservation, mark the slice `failed_no_usage`, log an
       error, and make `run_collect` exit 6 for it as for `saved_no_usage`.
     - Add a test with the line above that expects `spent_on_disk` to equal the slice's worst case.

### 🟡 Should fix (Important, non-blocking)

1. **Any increase to `VIDEO_TOKENS_PER_SECOND` lifts the submit block, even one still below the observed rate.**
   `audio_batch.py:169`. (This was 🔵 1 in the second review. The new input check makes it matter more.)
   - **Why:** `over_worst_case_jobs` clears a job once the constant is above the rate the job was sent at, by any
     amount. The docstring and plan doc say only "raise it".
   - **Path to passing the cap:**
     1. The verification run reports 45 tokens a second, and `collect` exits 5.
     2. Someone raises the constant from 29 to 30, and the block lifts.
     3. The next job reserves at 30 a second while it reads at 45, so a job of many slices can pass `--cap-usd`.
   - **Verified with fakes:** after a collect at 45 tokens a second, setting the constant to 30 makes
     `over_worst_case_jobs()` return `[]`, and a second submit creates a job.
   - **Fix:**
     - At collect, store each slice's observed rate in the manifest: (input tokens − prompt allowance) ÷ slice
       seconds.
     - Keep a job blocked until the constant is at least the highest rate it observed.
     - Print that rate in the refusal message.
2. **`Closes #3098` would close the issue with 2 of its 3 Done-when lines still open.** PR body. (Carried from both
   earlier reviews, still unchanged.)
   - Lines 2 and 3 wait on the owner's yes. AGENTS.md says to use `Refs #<issue>` for one part of a larger issue.
   - **Fix:** change the body to `Refs #3098`.
3. **A second `submit` while a job is in flight sends the same slices again.** `audio_batch.py:196`. (Carried, still
   unchanged.)
   - `plan_requests` skips a slice only when it has a saved reply, not when it has an outstanding
     `*-batch-pending.json`.
   - The cap holds, because both reservations are counted. But a re-run made to check on a job that is still running
     pays twice.
   - **Verified with fakes:** two `submit` calls for vidB create 2 jobs, and `spent_on_disk` comes to $0.0758.
   - **Fix:** skip, and log, a slice whose `transcribe-*-<start>-batch-pending.json` still has `requests > 0`, as
     `batch_backlog.is_in_flight` does for its videos.
4. **The verification run as written can't show whether `start_offset` and `end_offset` are honoured.**
   `web_docs/docs/development/topic-sentiment-diarization-plan.md:509`. (Carried, still unchanged.)
   - One slice of a meeting of 30 minutes or less costs the same whether batch applies the offsets or not.
   - **Fix:** use meetings longer than 30 minutes, with `minutes: 30` in the list so only the first slice is sent.
     Then check that the reported input comes to about 1,800 × the token rate and not the whole video. The new input
     flag would catch a whole-video bill, but only after a job has paid for it.

### 🔵 Nits / suggestions (Minor)

1. **The plan doc leaves out the new outcomes.** Section 4c says only that `collect` exits 5 when a slice "cost more".
   It should also name the input-over-reserved flag (exit 5) and a reply with no usage (exit 6, worst case kept).
2. **The job name is lost if the process crashes between `create_job` and the manifest write.** `run_submit:274-308`.
   The reservations stay counted, which is safe, but nothing can collect the job. (Carried.)
3. **Kept reservations have no clearing command.** `saved_no_usage` slices now add to this. A `release --job <id>`
   step, run after checking the console, would help. (Carried.)
4. **A usage block with an input count but no `candidatesTokenCount` prices output at 0.** `normalize_usage:104-108`.
   This is unlikely, but the input check can't catch it. The `saved_no_usage` rule could also apply when the reply has
   text and no output count.

## Done-when check (#3098)
| Line | Status |
|---|---|
| 1. `submit` and `collect` send Pass 1 through the Batch API with the same slices, prompt, slice reuse, `spent_on_disk` accounting (batch rate from `prices.yaml`) and cap rule as `transcribe`; tests use fakes | Mostly. The slices, prompt, reuse, price source and request config match. `spent_on_disk` can still under-count one failure path (🔴 1). |
| 2. Verification run of 2 meetings (at most $0.20, owner's yes), with the result written in the issue and the plan doc | Not done: waiting on the owner. As written it can't test the offsets (🟡 4). |
| 3. `batch` uses submit and collect by default if YouTube input is accepted | Not done: depends on line 2. |

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Partly | The branch name is right and the issue has all four parts. The body should say `Refs`, not `Closes` (🟡 2). |
| Conventional Commits | Pass | The `perf(llm)`, `fix(llm)` and `docs(pr-3141)` commits carry the co-author trailer. The merge commit has git's default message. |
| No fabricated data | Pass | The figures trace to saved replies. |
| New Python in `packages/` | Pass | `llm.gemini.audio_batch`, run through `python -m llm.gemini.audio_extract`. Nothing in `scripts/`. |
| dbt for transformations | N/A | |
| Naming / Keys / Calendar years | N/A | No models. |
| Scope label / match evidence | N/A | No UI. |
| Docs | Pass | Plan doc section 4c, under `web_docs/docs/development/` (🔵 1). |
| Telemetry and logging | Pass | `loguru`, plus a `record_llm_call` row per slice with `api_mode="batch"`. |
| Tests | Partly | 15 fake-only tests. The paths in 🔴 1, 🟡 1 and 🟡 3 have no test. |
| Shared libraries | Pass | The `llm` package tests ran (below). |
| Paid compute (AGENTS.md) | Pass | No API was called. The verification run waits on the owner's yes. |

## Test Coverage
- **Run locally on 1d0763ce8.** I used fakes only, with `TEST_PG_DSN` unset, the worktree's `packages/llm/src` first
  on `PYTHONPATH`, and main's venv.
  - `pytest packages/llm/src/llm/gemini/tests packages/llm/tests`: 1075 passed.
  - `ruff check` on `audio_batch.py`, `audio_extract.py` and `test_audio_batch.py`: clean.
- **Reproductions:** three scratch tests (fakes only, not committed) confirmed 🔴 1, 🟡 1 and 🟡 3. Their numbers are
  in each finding.
- **Not covered:** how the real Batch API handles YouTube `file_data` with `video_metadata`: whether it accepts it,
  how it counts the tokens, and whether it honours the offsets. That waits on the owner-approved run.
- **Not run:** a local `web_docs` build. CI's Documentation Build passed.

## Verdict
**request-changes.** Before merge:
1. Keep the reservation of an empty response that came back with no usage, flag it, and add a test (🔴 1).
2. Change `Closes #3098` to `Refs #3098` (🟡 2).

Worth doing in the same pass:
- Keep the submit block until the constant reaches the observed rate (🟡 1).
- Skip slices that already have an outstanding batch reservation (🟡 3).
- Make the verification run send the first 30 minutes of longer meetings, so it tests the offsets (🟡 4).

Once these are in and Backend Tests is green, the PR can merge. The verification run still waits on the owner's yes.

## Fixes (round 3), 2026-12-10

Each finding was reproduced with fakes before the change (no Gemini or Claude call, no real submit). Code in
`packages/llm/src/llm/gemini/audio_batch.py`, tests in `packages/llm/src/llm/gemini/tests/test_audio_batch.py`.

- **🔴 1, empty response with no usage settled at $0: real, fixed.** Reproduced: `finishReason: MAX_TOKENS`, no parts, no
  `usageMetadata` gave `spent_on_disk` 0.0 against a $0.0379 reservation. Now `collect_lines` settles a non-text line only
  when its cost is on disk (response with input tokens, saved to `-ended.json`) or it is an explicit request-level
  `error` row. Otherwise the slice is `failed_no_usage` (reservation kept) and `collect` exits 6. Tests: empty response
  without usage keeps the worst case; with usage it is priced and settled; an `error` row settles.
- **🟡 1, any raise lifts the block: real, fixed.** `collect` stores `observed_rate` (input tokens minus the prompt
  allowance, per second, highest over slices). `submit` stays refused until `VIDEO_TOKENS_PER_SECOND` reaches it, and
  the refusal prints the rate. A job flagged on cost alone (observed under the sent rate) still clears on any raise above
  the sent rate, since a rate cannot fix it otherwise. Test: 45 a second observed, constant 30 stays blocked, 46 clears.
- **🟡 2, `Closes` to `Refs`: real**, PR body edited to `Refs #3098`.
- **🟡 3, second submit re-sends in-flight slices: real, fixed.** `plan_requests` skips (and logs) a slice that has a
  `*-batch-pending.json` with `requests > 0`, or an unreadable one. Consequence to know: a `failed_no_usage` slice stays
  held until its reservation is cleared by hand (see nit 3, still no release command).
- **🟡 4, verification run can't show offsets: real**, plan doc now says to use meetings over 30 minutes with `minutes: 30`
  and to check the reported input.
- **🔵 1, plan doc outcomes: done.** **🔵 4, text with no output count: done**, treated as `saved_no_usage` (kept).
  **🔵 2 and 3** (crash between create_job and manifest write; a release command) left: they need a design call and are
  safe in the cap direction.

Self-audit, same class of bug, also fixed:
- A result line with neither `response` nor `error` was settled as "errored". It now keeps its reservation.
- A `key` repeated in the results file was skipped, so a second billed reply was dropped. Its usage is now saved under
  its own id (`...:repeatN`, `-repeatN-ended.json`), counted once, and nothing is settled or overwritten twice.
- A billed empty response (usage present) that is over its reserved input or worst case was not flagged. It is now
  `failed_over_worst_case` (exit 5, submit blocked).
- An unknown key in the results is logged instead of silently ignored.
Checked and left as is: duplicate `video_id` in the meetings list (deduped in submit and planning), idempotent re-collect
(`collected` flag and per-key results), `normalize_usage` on snake_case metadata.

Tests: `pytest packages/llm` 799 passed; ruff clean on the changed files.

## Round 4, 2026-12-10

**Verdict: approve-with-nits.** Reviewed `1d0763ce8..667d59313` (the audio_batch code and tests; the rest of that
range is `origin/main` merged in). Every round-3 fix holds when checked with fakes. I found one more path where the
over-rate flag was dropped and fixed it in this round (below). Nothing blocking is left.

### Round-3 fixes, checked against the code
- **🔴 1, empty response with no usage:** holds. `collect_lines` settles a line with no text only when a response
  with input tokens was saved to `-ended.json`, or the line is an `error` row (`_explicit_error`). A `MAX_TOKENS` stop
  with no `usageMetadata`, and a bare `{"key": ...}` line, keep their reservation, and `collect` exits 6. Tests cover both.
- **🟡 1, observed rate:** holds. When input passes its reservation, the observed rate is always above the rate the
  job was sent at, because the reservation's prompt allowance is at least `SLICE_PROMPT_TOKENS_MAX`. So every input
  flag waits for the constant to reach the observed rate. With the constant set to the observed rate, the reservation
  equals the billed input for a slice of the same length, and covers it for a shorter one.
- **🟡 2:** the PR body says `Refs #3098`.
- **🟡 3, in-flight slices:** holds. A slice that has a `*-batch-pending.json` with `requests > 0` is not resent.
  Probe: a partial result file (vidA:0 back, vidA:1800 missing) leaves `spent_on_disk` at the reply plus one worst
  case, and a second submit sends nothing (exit 2).
- **🟡 4, 🔵 1, 🔵 4:** done as described.
- **Self-audit items:**
  - A repeated key has its usage saved under `:repeatN`, so it is counted.
  - A crash after `collect_lines` and before the manifest write, then a second collect, counts the reply once. Probe:
    `spent_on_disk` is $0.0195, the cost of one reply.

### Findings, round 4

**🔴 Blocking:** none.

**🟡 Should fix**
1. **Fixed in this round: input over its reservation was not flagged when the reply had no output count.**
   `audio_batch.py:462-464`.
   - **The bug:** a text reply with a `promptTokenCount` and no `candidatesTokenCount` took the `saved_no_usage`
     branch, which ignores `over`. `collect` exited 6, `over_worst_case_jobs()` stayed `[]`, and the next submit
     reserved at the old rate.
   - **Why it matters:** it is the case the verification run looks for. The probe billed the whole video (168 tokens a
     second against 29 reserved): `observed_rate` was 167.6, but submit was not blocked. The next job would have cost
     about twice its reservations.
   - **The fix:** the branch keeps the reservation, but sets `saved_over_worst_case` when `over` is true. `collect`
     now exits 5 and submit is refused.
   - **Test:** `test_input_over_reserved_with_no_output_count_still_blocks_submit` fails without the fix and passes
     with it.
   - **Why not blocking before the fix:** it needed a usage block with an input count and no output count.
2. **A job flagged on cost alone clears on any raise of the constant** (`over_worst_case_requirements`). Left for
   #3146.
   - **How it happens:** with input inside its reservation, cost can pass the worst case only if output plus thinking
     is billed past `max_output_tokens`. A higher video rate doesn't fix that.
   - **Probe:** 32,768 output and 20,000 thinking tokens; `collect` exits 5; with the constant raised by 1,
     `over_worst_case_jobs()` returns `[]`.
   - **Why not blocking:** the API would have to bill past the output cap of its own request, and the interactive
     `transcribe` has the same rule. That matches this PR's contract, "same cap rule as `transcribe`".

**🔵 Nits**
1. **An `error` row that also carries a response with usage is settled at $0.** `bb.parse_result_line` drops the
   response when `error` is set. Probe: `spent_on_disk` was 0.0. The Batch API's error rows carry no response, so I
   left it.
2. **A repeated key whose later line has no usage is counted at $0** once the first line has settled the reservation.
   Probe: two lines for `vidB:0`, the second without usage; `spent_on_disk` = one reply. Keys are unique in the
   requests file, so this needs the service to return a key twice and bill it twice.
3. **The cap is per meeting list.** Two submits with different lists, each at the same `--cap-usd`, reserve more than
   the cap in total. Probe: $0.1136 reserved against a cap of $0.0947. `transcribe` works the same way, and the
   docstrings say so.
4. **Carried 🔵 2 and 3** (a crash between `create_job` and the manifest write; no release command for kept
   reservations): now in #3146 with 🟡 2. Both fail safe: the reservations stay counted.

### Checks
- `PYTHONPATH=packages/llm/src pytest packages/llm/src/llm/gemini/tests packages/llm/src/llm/claude/tests packages/llm/tests -q`,
  run with `TEST_PG_DSN` unset and main's venv:
  - 1166 passed on 667d59313;
  - 1167 passed with the round-4 fix.
- `ruff check` on `audio_batch.py`, `audio_extract.py` and `test_audio_batch.py`: clean.
- Probes ran with fakes only, from the scratchpad (not committed). No Gemini or Claude call was made, and nothing was
  submitted for real.
- CI on 667d59313: Frontend Build, Documentation Build, API Types, PR conventions and CodeQL pass. Backend Tests was
  pending.
- The paid verification run (Done-when line 2) still waits for the owner's yes. Merging this PR doesn't start it, and
  `batch` stays interactive.
