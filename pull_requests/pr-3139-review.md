---
pr: 3139
branch: perf/3099-free-topic-gate
title: "perf(llm): free gate skips passing-mention meetings before the paid read"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (read-only review, every finding traced in the code and re-measured on the warehouse)
head_sha: 9ebf959fa71a4f5e35782565198ec355b57aaaaa
verdict: approve-with-nits
---

# PR Review: perf(llm): free gate skips passing-mention meetings before the paid read

## Summary

The PR adds a free pre-read gate, `llm.gemini.topic_gate`. It reads only the warehouse: topic links, timed captions and
stored Jev topic screens. It adds `audio_extract gate --meetings --out` and `batch --gate`. The code works, and I
re-ran the PR's measurement on the 60 meetings already read and got the same numbers: 0, 6, 10 and 13 skipped at
`--max-skip-hits` 0 to 3, losing 0, 3, 4 and 7 meetings with sides or votes. Every Done-when line is met as written.
Note the result, though. With the default (`MAX_SKIP_HITS = 0`) the code can't skip anything: the only `skip` return
needs `0 < keyword_hits <= max_skip_hits`. So today the gate only puts meetings in order. The owner's "passing
mentions are not read" rule is measured and written down, but not carried out. Verdict: **approve-with-nits**. Nothing
blocks the merge. Three should-fix items belong together in a follow-up: `batch --gate` can't use the opt-in limits,
a cap under-count that would go live as soon as it can, and a missing `batch --gate` test.

## Scope of Change

- Files changed: 4 (+383 / -0)
- Areas touched: packages (`llm`), web_docs
- Commits: `9ebf959fa perf(llm): free gate skips passing-mention meetings before the paid read (#3099)` (plus the bot's
  `f6f46f86e docs(pr-3139): auto-write rubric review`, which this file replaces)
- Range reviewed: `c12541558..9ebf959fa`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions (linked issue) | pass |
| CodeQL (actions, js/ts, python) | pass |

The branch merges cleanly with the current `origin/main`, which has moved by #3133 and #3138 (`git merge-tree`).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. The DSN comes from `.env` / `OPEN_NAVIGATOR_DATABASE_URL` through the existing
  `_resolve_database_url`, and none is in the diff.
- **Fabricated data in a served path:** clean. Nothing in `api/` or `web_app/` changed. The figures in the docs are
  measured: I reproduced the 60-meeting table myself. I did not reproduce the 292-meeting Alabama figures, because the
  input list isn't in the PR.
- **Personal data / privacy:** clean. The gate reads caption text and topic ids, and it writes only video ids,
  counts and reasons.
- **Destructive or bulky data changes:** clean. The warehouse is only read (`select`), nothing is written, and no
  cache files are committed.

## Strengths

- **Honest measurement.** The PR reports that captions can't tell a short agenda item from a passing mention (one
  vote can be a single phrase hit), instead of tuning a threshold that looks good. The decision and its numbers are
  in `meeting-reading-tables.md`, as `AGENTS.md` asks.
- **Errs toward reading, and Jev only rescues.** With no captions, no phrase found or no Tier 1 link, the meeting is
  read. A Jev score can move a meeting to `read`, never to `skip`, which fits the "don't trust Jev where it fails"
  rule.
- **Free.** The gate makes no paid call. It reads the warehouse with read-only `select`s, and the cap logic in
  `batch` is untouched.
- **Captions joined across cues.** A phrase split across two captions is still found, and a test covers it.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`batch --gate` ignores `--read-minutes` and `--max-skip-hits`, so it can never skip.**
   `audio_extract.py:1403` calls `topic_gate.gate_meetings([m["video_id"] for m in meetings])` with the defaults, and
   the `batch` parser has no gate flags. With `MAX_SKIP_HITS = 0` every row is `read`, so `batch --gate` only puts
   meetings in order. The docs say "`--max-skip-hits N` loosens it" and "`batch --gate` reads only the `read`
   meetings", but a reader who checks `gate --max-skip-hits 1` and then runs `batch --gate` gets a different set of
   decisions. How I checked: I traced `gate_meeting`. At the default, `keyword_hits == 0` returns `read` at line 170
   and `keyword_hits > 0` returns `read` at line 174, so the only `skip` (line 186) can't be reached. **Fix:** pass
   the same two flags through `batch`, or let `batch --gate <rows.json>` use a saved `gate` output. Fix this together
   with item 2.

2. **Cap: once the gate skips meetings, `spent_on_disk` would leave out what they already cost.** In `run_batch`,
   `ids = [m["video_id"] for m in meetings]` (line 1416) and `spent = spent_on_disk(ids)` (line 1422) run after the
   gate has narrowed `meetings`. They feed the start check (`spent + gem + claude > ns.cap_usd`), `spent_before_usd`
   for transcribe, and the analyze budget. Here is a run that goes over the cap. Run 1: `batch --meetings L --out O
   --cap-usd 10` reads A and B for $6. Run 2: the same command with `--gate`, where the gate now skips A (from a
   looser limit, or because new captions or links changed its decision). `spent` counts only B, so the batch can
   spend about another $10 - spent(B) and end above $10 in total for list L. **No path reaches this today**, because
   the default never skips (item 1). It goes live as soon as item 1 is fixed or the default changes. **Fix:**
   compute `ids` from the unfiltered list before the gate narrows `meetings`, and add a test where a gate-skipped
   meeting has saved spend.

3. **No test exercises `batch --gate`.** `test_gate_cli_writes_rows_and_batch_gate_filters` only runs the `gate`
   command. `run_batch` with `gate=True` (filtering, priority order and the skip log) is never called. That leaves
   the Done-when line "`batch` takes `--gate` and logs the skipped meetings" and the owner's "in priority order"
   untested. **Fix:** add a `run_batch` test with `gate_meetings`, `spent_on_disk` and `run_transcribe` faked. It
   should check that a `skip` row is never transcribed, that `read` rows run highest `priority` first, and that the
   skip is logged.

4. **The owner rule is not carried out yet, and no follow-up issue is logged.** The default skips 0 of 60 and 0 of 292
   meetings, so passing-mention meetings are still read in full. That is the right call given the measurement, but
   `AGENTS.md` ("Follow-ups become issues") needs an `action-item` issue, linked from the PR, for a skip signal that
   reaches 0 lost. My own re-measurement adds a number to it: the stretch rule calls only 22 of the 60 meetings
   substantive, and 22 meetings outside that group still have a Tier 1 item in Pass 2. Candidate signals include
   agenda or minutes documents, which name agenda items directly, and the evidence passages in
   `topic_transcript_link`. That recall also means the `priority` order puts many meetings with real content at 0,
   behind meetings with longer runs of keywords.

### 🔵 Nits / suggestions (Minor)

- `topic_gate.priority_order` is never used: `run_batch` sorts with its own inline lambda. Use the helper or drop it.
- `topic_gate.py:89`: move `import bisect` inside `hit_seconds` to the top of the module.
- `meeting-reading-tables.md`: the last paragraph's final sentence runs to one line of about 330 characters. The rest
  of the page wraps at 120.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `perf/3099-free-topic-gate`; `Closes #3099`; the issue has all four parts and a dated owner addition. A follow-up issue is still needed (finding 4) |
| Conventional Commits | Pass | `perf(llm): …` with the co-author trailer |
| No fabricated data | Pass | No served path touched; the doc figures are measured (60-meeting table reproduced) |
| New Python in `packages/` | Pass | `llm.gemini.topic_gate`; entry point is the `python -m llm.gemini.audio_extract gate` subcommand |
| dbt for transformations | Pass | Python only selects which meetings to send to a paid read (orchestration); no mart logic |
| Naming | n/a | No models |
| Keys | n/a | No `public` models |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | No UI |
| Docs | Pass | `web_docs/docs/development/meeting-reading-tables.md`, existing page with a new section |
| Telemetry and logging | Pass | `loguru` (`logger.info` / `logger.success`) |
| Tests | Partial | Gate logic tested; `batch --gate` untested (finding 3) |
| Shared libraries | Pass | `llm` suite run locally: 319 + 799 = 1,118 passed; no package outside `llm` imports `audio_extract` or `topic_gate` |

## Test Coverage

- **Tested:** splitting runs of hits at the gap limit; a phrase split across two captions; a short stretch of talk
  in a long meeting is read; scattered mentions are skipped only above the hit limit; Jev rescues but never skips;
  meetings that can't be judged are read; priority order; and that `gate` writes its rows.
- **Not tested:** `run_batch` with `--gate` (filtering, order, skip log), and the cap with gate-skipped meetings
  (findings 2 and 3).
- **Run locally:**
  - `pytest packages/llm/src/llm` (319 passed) and `pytest packages/llm/tests` (799 passed), both without
    `TEST_PG_DSN`.
  - `ruff check` on the changed files: clean. `ruff format --check` would reformat them, but `audio_extract.py` on
    `main` isn't formatted either and CI doesn't run it.
  - Read-only re-measurement of the gate on the 60 meetings under `on-3042/data/cache/gemini_audio` against the local
    warehouse (`localhost:5433`). Truth was a Tier 1 item, side or vote in the latest Pass 2 report. The results
    match the PR's table.
- No dbt models changed. No paid API was called.

## Verdict

**approve-with-nits.** Nothing blocks the merge: the default can't skip, so the cap problem in finding 2 can't happen
yet. Open one `action-item` issue covering findings 1 to 4 and link it from the PR. Fix findings 1, 2 and 3 in the same
change, and fix finding 2 before or with finding 1, because finding 1 is what makes finding 2 happen.
