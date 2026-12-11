---
pr: 3086
branch: fix/3084-gemini-cost-cap-edges
title: "fix(llm): Gemini cost-cap edges (#3084)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (read-only review run by the workflow's review agent; no reviewer subagent was available in this session)
head_sha: af64a55aed041afdacca09ed54f73b59feb2b59c
verdict: approve-with-nits
---

# PR Review: fix(llm): Gemini cost-cap edges (#3084)

## Summary

The PR fixes the four cost-cap edges the #3080 final verifier found in `packages/llm/src/llm/gemini/audio_extract.py`:

- (a) Run files now get a per-run stamp (`_run_stamp()`: the UTC second, the pid and 4 random hex characters).
- (b) A slice that ends incomplete (`InteractionEnded`) and costs more than its reserved worst case now stops the run
  with exit 4 and sets `over_worst_case_slice_second`.
- (c) The fact that `stopped_over_worst_case` doesn't hold across a rerun is written in the `run_batch` docstring and in
  the plan page.
- (d) `run_smoke` now counts `spent_on_disk([video_id])` against `--cap-usd`.

I traced each change in the code and ran `pytest packages/llm` (799 passed). I also ran mutation checks. The four
changed or new tests fail against main's `audio_extract.py`, so they are real regression tests. One gap: forcing the
new stop onto every incomplete slice still passes the whole suite, because the only test of an incomplete slice under
its worst case was rewritten to expect the new stop. That and three small items are non-blocking, so the verdict is
approve-with-nits. No paid call is made anywhere: every test uses fakes.

## Scope of Change

- Files changed: 3 (+113 / -7), plus this review file
- Areas touched: packages (`llm`), web_docs
- Commits:
  - af64a55ae fix(llm): Gemini cost-cap edges, unique run files, incomplete-slice stop, smoke counts disk spend
  - ed3486114 docs(pr-3086): auto-write rubric review [skip review] (CI bot, replaced by this file)
- Range reviewed: `c0414fde8..af64a55ae`

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pending when this was written (the same suite passed locally, see Test Coverage) |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL (actions, javascript-typescript, python) | pass |
| Write pull_requests/pr-N-review.md | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. The only key in the diff is the fake test key `"k"` under `GEMINI_API_KEY_1`, which already
  appears in the existing test fakes.
- **Fabricated data in a served path:** clean. Nothing in `api/` or `web_app/src/` changed. The token counts are inside
  test fakes.
- **Personal data / privacy and data ethics:** clean. No person data. The test place (`Athens`, `AL`) is a public
  jurisdiction.
- **Destructive or bulky data changes:** clean. Nothing is deleted from `data/cache/`, no large files are added, and
  no warehouse table changes.

## Strengths

- (b) uses the same stop as a completed slice over its worst case: it sets `over_worst_at`, sets `stopped_at = end`
  when slices remain, and breaks. It does this after the ended state is saved and the reservation is settled at the
  real cost. As a result, `record_llm_call` logs `slice_over_worst_case`, and `run_batch` (line 1436) marks the row
  `stopped_over_worst_case` with no change to the batch.
- The new stamp keeps every glob and parse that reads run files working. I checked:
  - `saved_slice` (`transcribe-*-{start:05d}-raw.json`, sorted by name; the time prefix still leads);
  - `run_restitch` (`transcribe-{stamp}-NNNNN-raw.json` and `split("-")[-2]`);
  - `spent_on_disk` and `pending_on_disk` (`*-pending.json`, `*-raw.json`, `*-ended.json`, `*-poll.json`);
  - `pass2_review._latest` (`transcribe-*-compare.json`).
- (d) prices the smoke run's own files with the existing helpers. Smoke writes `{PROMPT_VERSION}-{stamp}-pending.json`
  and `-raw.json` in the same cache folder, so a second smoke run counts the first one.
- The tests are real regression tests. Against main's `audio_extract.py`, all four fail:
  `test_two_runs_in_the_same_second_keep_both_pending_files`,
  `test_an_incomplete_slice_over_its_worst_case_stops_with_exit_4`,
  `test_smoke_counts_spend_already_on_disk_against_the_cap` and the changed
  `test_an_interaction_that_ends_incomplete_is_saved_and_priced`.
- The docs bullet is in the governed page, as Done-when asks.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **The incomplete-slice path under its worst case no longer has a test.**
   `packages/llm/src/llm/gemini/tests/test_audio_extract.py:452-475`.
   - What happened: `test_an_interaction_that_ends_incomplete_is_saved_and_priced` was the only test where a slice ends
     incomplete. It now expects exit 4, because its fixture bills $0.1238 against a $0.0758 worst case. That fixture
     is the 12-10 Birmingham slice, which wrote 65,532 output tokens before a 30-minute slice's cap was cut to 32,768.
     The second `InteractionEnded` test (line 697) is also over its worst case.
   - Why it matters: the realistic case today goes untested. A slice that hits its 32,768-token cap ends incomplete and
     is billed under its worst case. That case should save the state, settle at the real cost, and then re-raise into
     `transcribe_failed_9` (or stop cleanly when the video already ended).
   - How it was verified: I made a mutation copy with `if ended_cost > worst:` changed to `if True:`, which stops on
     every incomplete slice. All 32 tests in the file still pass.
   - Fix: keep the changed test and add one with an incomplete slice under its worst case, for example
     `total_output_tokens` ≤ `slice_max_output_tokens(1800)` and about 50,941 video tokens. It should assert that
     `InteractionEnded` is raised, or that the batch row is `transcribe_failed_9`, and that the ended file is counted
     once at its real cost by `spent_on_disk`.

### 🔵 Nits / suggestions (Minor)

1. **The incomplete branch prices the same usage twice.** `audio_extract.py:1134` and `:1137`.
   `gemini_usage_cost(err.state.get("usage") or {})` is computed for `run_cost +=` and again for `ended_cost`. Compute
   it once (`ended_cost = ...; run_cost += ended_cost`) so the two can't drift.
2. **No test shows the batch status that Done-when names.** Done-when says the batch "marks the meeting
   `stopped_over_worst_case`; with a test". The new test asserts exit 4 and `over_worst_case_slice_second == 0`, which
   is what `run_batch` (line 1436) keys on. But no test anywhere asserts a `stopped_over_worst_case` row: grep finds
   none in `packages/llm/src/llm/gemini/tests/`, and that gap predates this PR (#3080). A `run_batch` test with
   `EndedOverWorst` would close it.
3. **The `restitch --stamp` help shows the old format.** `audio_extract.py:2035` still says
   `e.g. 20261210T193555Z`. New runs are stamped like `20261210T193555Z-12345a1b2`. Update the example so an operator
   passes the whole stamp.
4. **The analyze step keeps a one-second stamp for its own held files.** `run_analyze` (`audio_extract.py:1783`) still
   uses `datetime.now(UTC).strftime(...)` for `pass2-…-{stamp}-{model}-pending.json`. A same-second rerun after a crash
   could overwrite a held Claude reservation in the same way (a). That is outside #3084's wording, which names the
   transcribe pending, poll and ended files, and it isn't reachable with real timing. Using `_run_stamp()` there is a
   one-line change; otherwise open an `action-item`.

## Done-when check (#3084)

| Done when | Met? | Evidence |
|---|---|---|
| Pending, poll and ended names unique per run; test where two runs share a stamp and both pending files survive | Yes | `_run_stamp()` (pid + random suffix) is used for every transcribe and smoke file. `test_two_runs_in_the_same_second_keep_both_pending_files` freezes `datetime` and sees 2 pending files and `spent_on_disk == 2 × worst`. It fails on main. |
| `InteractionEnded` compares the cost with `worst`; when higher, sets `over_worst_case_slice_second` and returns 4, so the batch marks `stopped_over_worst_case`; with a test | Yes (see nit 2) | Lines 1137-1151. `test_an_incomplete_slice_over_its_worst_case_stops_with_exit_4` checks exit 4, the field set to 0, one POST only, and the ended file counted. The batch row mapping already exists and isn't tested directly. |
| `run_batch` docstring and `topic-sentiment-diarization-plan.md` say `stopped_over_worst_case` doesn't hold across a rerun and the constant must be fixed first | Yes | Docstring at line 1371. The plan page has the "Cost-cap edges (12-10, #3084)" bullet. |
| `run_smoke` counts `spent_on_disk([video_id])` against the cap, with a test | Yes | Lines 419-427. `test_smoke_counts_spend_already_on_disk_against_the_cap`: $4.95 pending plus the 10-minute worst case is over $5, so it exits 2 with no POST. It fails on main. |
| All tests use fakes; no Gemini or Claude call and no run | Yes | `_http`, `_poll` and `httpx.post` are faked, and `_api_keys` returns a fake key. Nothing paid was run in this review either. |

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/3084-gemini-cost-cap-edges`, the body has `Closes #3084`, the issue has all four parts, and the PR conventions check passes. The implementer opened no follow-ups. Nit 4 could become one. |
| Conventional Commits | Yes | `fix(llm): …` with the `Co-Authored-By: Claude Opus 5.5` trailer. |
| No fabricated data | Yes | Scan clean. |
| New Python in `packages/` | Yes | Nothing in `scripts/`. |
| dbt for transformations | N/A | No SQL or JSONB logic. |
| Naming | N/A | |
| Keys | N/A | No models. |
| Calendar years | N/A | |
| Scope label matches filter | N/A | No UI. |
| Match evidence on filtered tiles | N/A | |
| Docs | Yes | One bullet added to the existing `web_docs/docs/development/topic-sentiment-diarization-plan.md`. The Documentation Build passes. |
| Telemetry and logging | Yes | The new stop logs with `loguru` `logger.error`. |
| Tests | Mostly | Each fix has a test that fails on main. The incomplete-under-worst path lost its only test (🟡 1). |
| Shared libraries | Yes | `audio_extract` is imported only inside `packages/llm` (`pass2_review`, `claude/meeting_pass2` and their tests). The whole `packages/llm` suite was run. |

## Test Coverage

Run locally on `af64a55ae`, with this worktree's `packages/llm/src` on `PYTHONPATH`, main's `.venv` interpreter and
`TEST_PG_DSN` unset:

- `pytest packages/llm`: **799 passed**.
- `ruff check` on `audio_extract.py` and `test_audio_extract.py`: all checks passed.
- Mutation copy 1 (main's `audio_extract.py` with the PR's tests): 4 failed, 28 passed. These are the three new tests
  and the changed incomplete-slice test, so the tests catch the old behaviour.
- Mutation copy 2 (`if ended_cost > worst:` changed to `if True:`): 32 passed. No test covers an incomplete slice under
  its worst case (🟡 1).

Not run, because nothing in those areas changed: web_app tsc/vitest, dbt, API tests, ODCS regen. The warehouse and the
UI weren't touched, so nothing was checked against live data.

## Verdict

**approve-with-nits.** All four Done-when items are met, the scans are clean, and the tests are real regression tests.
Before or soon after merge, add the incomplete-under-worst-case test (🟡 1). The nits are optional; nit 4 could also
become an `action-item`.
