---
pr: 4902
branch: feat/4892-openpublica-speaker-names
title: "feat(openpublica): name Open Publica speaker numbers from introductions, chair calls and roll call"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: general-purpose subagent (read-only) and coordinator
head_sha: a532d3f47
verdict: approve-with-nits
---

# PR Review: feat(openpublica): name Open Publica speaker numbers from introductions, chair calls and roll call

## Summary

The PR adds a free, rules-only step, `ingestion.openpublica.speaker_names`. It ties self-introductions, chair calls and roll-call answers to Open Publica speaker numbers and stores the result in `bronze.bronze_openpublica_speaker_name`. `llm.openpublica.turns` then fills the numbers Open Publica left unnamed, so the full meeting read gets names. The step is scheduled in three places: as the light `speaker-names` batch step (started by Run all), at the start of `analyze-full`, and after the 3 a.m. Open Publica pull.

The first review pass found two important rule weaknesses and four minor issues (roll-call false positives, a chair call landing on an interjection, the school board check, the window base, concurrent writes, tests). All of them were fixed on the branch in 85f6d54fe and covered by new tests. The verdict is approve-with-nits: the nits below are polish, not defects.

## Scope of Change
- Files changed: 11 (+1151 / -7, excluding this review file)
- Areas touched: packages (ingestion, llm, scrapers launcher), api (batch step lists), web_docs, systemd unit, tests
- Commits:
  - 92f5c1f39 feat(openpublica): name Open Publica speaker numbers from introductions, chair calls and roll call (#4892)
  - d68535fe1 Merge remote-tracking branch 'origin/main'
  - 05778efc4 docs(pr-4902): auto-write rubric review [skip review]
  - 85f6d54fe fix(openpublica): tighten roll-call and chair-call naming after review (#4892)
  - a532d3f47 Merge branch (bot review commit)
- Range reviewed: `50c7ed87e..a532d3f47`

## CI Status
| Check | Status |
|---|---|
| Documentation Build | pass on d68535fe1; re-running on head |
| PR conventions (linked issue) | pass |
| Backend Tests, API Types | running on head |
| Frontend Build | skipped (no web_app change) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean. No numbers are added to `api/` or `web_app/`. The counts in the docs come from a measured dry run.
- **Personal data and privacy:**
  - Heard names stay in bronze (the private warehouse).
  - In served turn files, non-officials are "First L.".
  - A speaker whose turn says they are a student or a minor is never named.
  - Derived names of non-officials are dropped at school board meetings, and at meetings we can't place.
  - A chair-call name is never kept on an official.
  - Clean.
- **Destructive data changes:** `write_names` removes stale rows only for the meeting it is rewriting, in its own new table (an upsert plus removing speaker numbers no longer present). Nothing in `data/cache/` is touched. Clean.

## Strengths
- The rules are a pure function (`name_speakers`) with a versioned extractor and a CHECK on `name_source`. They are easy to test and re-run.
- Privacy defaults are conservative: Open Publica's names win, a conflict leaves the speaker unnamed, a minor is suppressed, and an unplaced meeting counts as a school board.
- Scheduling is failure-tolerant: `ExecStartPost=-` and `|| echo WARNING` never block the pull or the analysis.
- The cost is measured, not guessed: about 520 meetings a minute, so the full backlog takes about 40 minutes.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None open. Fixed on the branch:
- **Roll-call false positives.** "Motion by Commissioner Jones" followed by "Aye." named the next speaker.
  - Verified with a snippet; it is now rejected.
  - A roll call now needs a short turn or the word "roll", and never follows "by", "motion", "second" or "thanks".
  - Tests: `test_motion_by_or_thank_you_is_not_a_roll_call`, `test_long_turn_ending_in_a_name_is_not_a_roll_call_unless_it_says_roll`.
- **Chair call naming an interjection.** "Thank you madam chair" from someone in between took the called person's name.
  - Short interjections are now skipped, and the student check reads the called person's own words.
  - Test: `test_chair_call_skips_a_short_interjection_and_checks_the_called_person`.

### 🔵 Nits / suggestions (Minor)
- Fixed:
  - The school board check also matches by name and title, and treats an unplaced meeting as a school board (`is_school_board`, tested).
  - The window counts from the end of the calling turn (tested).
  - `write_names` upserts, so Run all's step and analyze-full's step can't collide on the primary key.
- Open:
  - `packages/ingestion/src/ingestion/openpublica/speaker_names.py` `select_meeting_ids` took 19 to 86 s depending on warehouse load, because the `raw -> 'segments' -> 0 ? 'speaker'` filter reads every transcript's JSON. A `has_speakers` column set at load time would make the nightly run take seconds.
  - The Batch Job Status page has no funnel row for this step, so its coverage isn't visible there yet.
  - The `select_meeting_ids` and `write_names` SQL has no database test. It was exercised by dry runs on the warehouse, and the backfill run after merge will exercise the write path.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #4892 with the four parts and a dated change line; branch `feat/4892-…`; `Closes #4892`; Jira SCRUM-2892 under READ-3.1 |
| Conventional Commits | ✅ | feat/fix with co-author trailer |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | `python -m ingestion.openpublica.speaker_names`; nothing in `scripts/` |
| dbt for transformations | ✅ | Text extraction by rules in Python, the same as `speaker_intros` (ingestion layer); no SQL logic moved out of dbt |
| Naming | ✅ | n/a |
| Keys | ✅ | Bronze table PK `(meeting_id, speaker_number)`; nothing new in `public` |
| Calendar years | ✅ | n/a |
| Docs | ✅ | `speaker-names-from-self-introductions.md` and `data-sources/openpublica.md` updated |
| Telemetry and logging | ✅ | loguru |
| Tests | ✅ | 26 new tests (16 + 6 + 4); each rule and each review case has one |
| Shared libraries | ✅ | ingestion, llm and api/launcher tests run: 128 passed |

## Test Coverage
New tests:
- `packages/ingestion/tests/test_openpublica_speaker_names_4892.py`: 16 tests, one per rule, plus conflict, minors, Open Publica winning and each review case.
- `packages/llm/tests/test_openpublica_turns_derived_names_4892.py`: 6 tests covering the fill, First L., the school board drop, no chair-call name on an official, and `is_school_board`.
- `tests/test_speaker_names_step_4892.py`: 4 tests covering the launcher order, Run all, no VPN wait, and the nightly unit.

Run locally after the fixes: 128 passed across these suites and `test_openpublica_turns_3410`, `test_openpublica_coverage_3413`, `test_openpublica_thin_text_3413`, `test_speaker_intros`, `test_batch_job_stage_controls_761`, `test_batch_job_light_full` and `test_youtube_launcher_lock_4444`. `ruff check` is clean on the changed Python.

The dry run on the warehouse covered the 500 newest diarized meetings: 1,632 speaker numbers newly named, 283 conflicts, 76 suppressed. I checked 36 names by hand before the fixes.

## Verdict
approve-with-nits. Nothing blocking. Merge when the required checks are green on the head.
