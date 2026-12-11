---
pr: 3142
branch: perf/3140-haiku-topic-screen
title: "perf(llm): Haiku caption screen picks meetings that substantively discuss a topic"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: python-packages-specialist subagent (read-only) and coordinator (Claude Opus 5.5)
head_sha: f60c2a9a8efa3861d3a272fbe32b307512a04acb
verdict: approve-with-nits
---

# PR Review: perf(llm): Haiku caption screen picks meetings that substantively discuss a topic

## Summary
The PR adds `python -m llm.claude.topic_screen`. It reads a meeting's stored captions once on `claude-haiku-5-5` and
answers `read` or `skip` according to whether a Tier 1 topic is discussed substantively. Every yes needs a quote that
code finds in the captions. The cost cap is meant to follow `audio_extract`. The design matches #3140, prices come from
`prices.yaml` (via `meeting_pass2.estimate_usd` and `cost_usd`), and caching works: the calibration run's usage log
shows cache reads of 1,324 tokens on 79 of 81 calls. The cap still has two holes, though:
- An attempt with no usable usage is counted at $0.
- A crashed run's on-disk reservation is never read back.

The decision also falls to `skip` in two cases where the design says `read`. The verdict is **request-changes** until
these are fixed.

## Scope of Change
- Files changed: 3, plus this review (+875 / -0)
- Areas touched: packages (llm), web_docs
- Commits:
  - acaf950d9 perf(llm): Haiku caption screen picks meetings that substantively discuss a topic (#3140)
  - ae3785b97 Merge branch 'main' into perf/3140-haiku-topic-screen
  - f60c2a9a8 docs(pr-3142): auto-write rubric review [skip review]
- Range reviewed: `ea1353607..f60c2a9a8`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| API Types | pass |
| Backend Tests | pending at review time |
| PR conventions | pass |
| CodeQL / Analyze | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys or credentialed URLs. The client reads `ANTHROPIC_API_KEY` from the environment.
- **Fabricated data in a served path:** clean. Nothing touches `api/` or `web_app/src/`. The calibration figures in
  the docs come from a recorded run.
- **Personal data and privacy:** clean. The screen reads public meeting captions. The prompt asks about topics, not
  people, and infers no traits.
- **Destructive or bulky data changes:** clean. `load_cues` only reads bronze. Files are written only under
  `data/cache/gemini_audio/<video_id>/`, and nothing is deleted except the screen's own `*-pending.json`.

## Strengths
- The quote check is done by code. `CaptionIndex.find` normalizes both sides the same way, and `t_sec` comes from where
  the quote is found, not from the model. The bisect offsets were checked by hand.
- The worst case of a call (prompt, cached prefix at the write rate, output at its cap) times `1 + RETRIES` is checked
  before the call. It covers the at most 2 billed attempts that `call_screen` can make. A refused attempt is not
  billed and does not use up a retry.
- The paid client has `max_retries=0`. `record_llm_call` runs on every attempt and never loses the reply.
- It leans toward `read` in most failure paths: no captions, too long, a count failure, an unparseable reply, an
  unverified quote.

## Findings
### 🔴 Blocking (Critical)
1. **`topic_screen.py:329-338`: a billed attempt with no usable usage is counted at $0.** The worst-case estimate is
   used only when `error is not None`. When the call returns text with no error but `usage.input_tokens` or
   `output_tokens` is missing (`_usage_row` passes `None` through), `cost_usd()` returns `None` and `total += 0`.
   `pending.settled(worst)` records the worst case on disk, but `pending.clear()` at line 546 drops it once the row is
   saved with `cost_usd` 0. The run's `spent` then under-counts.
   - Verified by reading `meeting_pass2.cost_usd` and `text_client._usage_row`, and with a fake client whose usage
     fields are `None`: the row came back with `cost_usd == 0`.
   - Fix: estimate whenever `cost is None and not refused`.
2. **`topic_screen.py:579`: the cap ignores what is already on disk, unlike `audio_extract`.** `run()` starts
   `spent = 0.0`, and nothing reads the `topic-screen-v1-*-pending.json` reservations a crashed run leaves behind.
   Those requests may have been billed. `audio_extract` counts them (and earlier paid work) through
   `spent_on_disk`/`pending_on_disk`, which is what makes "a rerun can't pay for the same request again out of the same
   cap" hold. Here the reservation is written but never used.
   - Verified by tracing `run()` and `screen_meeting()`. Neither reads a pending file.
   - Fix: start `spent` at the saved rows' `cost_usd` plus the leftover screen reservations for the listed meetings,
     and refuse to run on an unreadable reservation.

### 🟡 Should fix (Important, non-blocking)
3. **`topic_screen.py:217-222`: a yes on a topic id the code doesn't know gives `skip`.** Rows whose `topic_id` is not
   in `TIER1_TOPICS` (a misspelled `data-center`, say), and malformed rows, are dropped silently. `decide()` then sees
   nothing and returns `skip`. This goes against "errs toward read" and the recall goal, and
   `test_unknown_topic_is_ignored` asserts it.
   - Fix: put such rows in `unverified`.
4. **`topic_screen.py:528-531`: a failed call whose text parses can still `skip`.** A truncated reply (raised as
   `ClaudeTruncatedError` carrying `text`) that parses as `{"topics": []}` gives `skip`, and the error goes only into
   `note`.
   - Fix: when `res["error"]` is set, the decision is `read`.
5. **`topic_screen.py:545`: a row is saved even when every attempt was refused (not billed).** A transient 529 then
   fixes that meeting at `read` for good under `topic-screen-v1`, which sends it to a Gemini read costing about $0.08
   instead of a Haiku screen costing about $0.002.
   - Fix: don't save a row when the call cost nothing, returned no text and failed.

### 🔵 Nits / suggestions (Minor)
6. `topic_screen.py:459`: the saved row is keyed by prompt version and model only. If a meeting's captions are
   re-ingested, the old decision is reused. A caption hash in the row would catch that. Left as is.
7. `CaptionIndex.find` accepts a quote that spans two caption lines, although the prompt asks for one line. `t_sec` is
   still the line where the quote starts, so this is harmless. Left as is.
8. Out of scope, filed as #3144: `pytest.ini` `norecursedirs` excludes `packages/llm/src`, so neither `pytest
   packages/llm` nor CI's Backend Tests collects `packages/llm/src/llm/**/tests/` (14 files, this PR's tests among
   them). They only run when their paths are passed explicitly, as the PR's own verification did.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `perf/3140-…`, `Closes #3140`, and the issue has all four parts |
| Conventional Commits | Yes | `perf(llm): …` |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | `python -m llm.claude.topic_screen` with an argparse `main()` |
| dbt for transformations | Yes | Python does only the read-only bronze fetch and the LLM call |
| Naming / keys / calendar years | n/a | No models or tables |
| Docs | Yes | `meeting-reading-tables.md` explains how the screen and the free gate combine |
| Telemetry and logging | Yes | loguru, plus `record_llm_call` |
| Tests | Partial | 13 fake-client tests. None covered findings 1 to 5 |
| Shared libraries | Yes | `packages/llm` tests pass (see below) |
| Paid compute | Yes | The review made no paid call. The live 213-meeting run is a separate paid run |

## Test Coverage
- `PYTHONPATH=packages/llm/src .venv/bin/python -m pytest packages/llm -q`: 799 passed. This path does not collect the
  `src/llm/**/tests` files (#3144).
- `pytest packages/llm/src/llm/claude packages/llm/src/llm/gemini/tests/test_audio_extract.py
  packages/llm/src/llm/gemini/tests/test_topic_gate.py`: passed.
- `ruff check` and `ruff format --check` on the changed files: clean.
- Calibration claims: the usage log has 81 `topic_screen` calls on Haiku 5.5 with cache reads. The 60-meeting recall
  figures could not be re-derived without the run's truth file. Not checked.

## Verdict
**request-changes.** Fix findings 1 and 2, the cap holes, with tests first. Findings 3 to 5 are small and should go in
the same change.

## Fixes (2026-12-10, coordinator, on this branch)

All five findings (1 to 5) are fixed, with tests. No paid call was made and the screen was not run.

1. `call_screen` counts every attempt that wasn't refused at its worst case when its usage is missing
   (`if cost is None and not refused`). Test: `test_a_reply_with_no_usage_is_counted_at_its_worst_case`.
2. The new `spent_on_disk(video_ids, model)` adds up the saved rows' `cost_usd` and every leftover
   `topic-screen-v1-*-pending.json` (unsettled requests at their worst case, plus settled `paid_usd`). `run()` starts
   `spent` from it, so the cap covers the listed meetings in total, as `audio_extract` does. An unreadable reservation
   raises. The docstring, the `--cap-usd` help and the docs page say so. Tests:
   `test_cap_counts_saved_rows_and_leftover_reservations` (a $0.60 cap with $0.60 on disk sends nothing and exits 2)
   and `test_an_unreadable_reservation_stops_the_run`.
3. A row with an unknown topic id, or a malformed row, goes to `unverified`, so the meeting is `read`. Test:
   `test_unknown_topic_still_reads`, which replaces `test_unknown_topic_is_ignored`.
4. When a call fails, the decision is `read` even if its text parses. Test:
   `test_a_failed_call_whose_text_parses_still_reads` (a `max_tokens` stop with `{"topics": []}`).
5. A row is not saved when every attempt was refused (no cost, no text), so a rerun screens that meeting. Test:
   `test_a_refused_call_reads_is_free_and_is_not_saved` (529 three times: `read`, $0, no row or pending file, and the
   rerun skips).

Re-check:
- Each of the 6 new or changed tests fails on the old `topic_screen.py` and passes on the new one.
- `pytest packages/llm/src/llm/claude/tests/test_topic_screen.py`: 18 passed.
- `pytest packages/llm/src/llm/claude packages/llm/src/llm/gemini/tests/test_audio_extract.py
  packages/llm/src/llm/gemini/tests/test_topic_gate.py`: 141 passed.
- `pytest packages/llm`: 799 passed.
- `ruff check` and `ruff format`: clean.

Nits 6 and 7 stay as they are, and nit 8 is #3144. Verdict after the fixes: **approve-with-nits**.

Effect on the calibration numbers: none for the 60 meetings already screened, because their rows are reused. On a
rerun over the same 60 with a cap, the $0.21 already saved there now counts toward that cap.
