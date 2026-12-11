---
pr: 3184
branch: feat/3090-meeting-turns
title: "feat(web): meeting page shows Claude's summary and the speaker-turn transcript (#3090)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: general-purpose subagent (Sonnet, read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(web): meeting page shows Claude's summary and the speaker-turn transcript (#3090)

## Summary

Part 2 of #3090. It adds the dbt mart `meeting_reading_turn`, a privacy-filtered speaker-turn transcript served in
`public`, and `GET /api/meeting/{id}/turns`. The meeting's summary now prefers Claude's Pass 2 summary, and
`transcript_kind` says when turns exist. The meeting page draws the turns under the summary (who spoke, when, click to
jump), and falls back to captions otherwise.

The reviewer found no critical privacy leak or correctness bug. It raised four important points. Three were fixed in
this PR: a student speaker's other turns, private speakers' words at a school board, and two allowlist words that are
surnames. The fourth is the allowlist rule's documented gap (#3116), now covered by a fixture and named in the docs.

Verdict: approve-with-nits.

## Scope of Change

- Files changed: 23 (excluding the generated `api.types.ts` and the screenshots), plus the review fixes commit
- Areas touched: dbt_project, api, web_app, web_docs, packages (hosting classification), tests
- Commits:
  - 01e58296d feat(web): meeting page shows Claude's summary and the speaker-turn transcript (#3090)
  - 6d7dfa9f8 docs(pr): screenshots for #3184 (meeting page speaker turns)
  - 588831d81 docs(pr-3184): auto-write rubric review [skip review] (CI bot)
  - fix(dbt,api): review fixes (student speaker, school board text, allowlist surnames) and this review
- Range reviewed: `a715e12ef..HEAD`

## CI Status

| Check | Status |
|---|---|
| PR conventions (linked issue) | pass |
| CodeQL / Analyze | pass |
| Frontend Build, Documentation Build, Backend Tests, API Types | pending on the review-fix commit; the merge waits for green |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. No keys, tokens or credentialed URLs. `profiles.yml` stays gitignored.
- **Fabricated data in a served path:** clean.
  - Every figure comes from the warehouse. The summary is null when no source has one.
  - Held-back turn text is null and shown as "[held back for privacy]", never replaced with stand-in text.
  - The fixture strings live only in dbt tests and vitest/pytest files.
- **Personal data / privacy:** clean after the fixes.
  - Flagged turns are left out, along with the flagged speaker's run and every turn of a flagged private speaker. Every turn of a speaker labelled `student` is left out too.
  - Residents show as "First L." or by role only. Officials are named only when the roster confirms them.
  - Turn text runs through the #3085 allowlist filter and is held back when a capitalised word can't be proven safe.
  - At a school board, a private speaker's name and words are held back in the API.
  - The raw turn text and heard names are not in the mart, so neither gold nor public has them.
- **Destructive or bulky data changes:** none.
  - The mart is a new table built by dbt.
  - Four PNG screenshots (about 840 KB) go through LFS.
  - The new table is classified `NON_SERVING` for Neon and Lakebase.

## Strengths

- Privacy is layered: rows are left out in dbt, names follow the roster rule, text passes the allowlist filter, and the API adds its own redaction.
- The fixture test runs the same macros the mart uses, so the test and the served logic cannot drift.
- The UI degrades cleanly. Empty turns fall back to captions, held-back words are marked rather than hidden, and the ⓘ says what is left out.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **Fixed: a student speaker's other turns.**
   - Where: `dbt_project/models/marts/meeting_reading_turn.sql`, `kept`.
   - The problem: only turns whose own role was `student` were dropped. A `speaker_label` with one `student` turn and `public` on its other turns would have had those other turns served.
   - Verified in the code. Now every turn of a label with any `student` turn is dropped (`student_speaker`).
   - The data test `assert_meeting_reading_turn_excludes_flagged` now checks by label.
2. **Fixed: a private speaker's words at a school board.**
   - Where: `api/routes/meetings.py`, `get_meeting_turns`.
   - The problem: the name was hidden but the words were still served.
   - Now `text` is null for a non-official speaker at a school board too.
   - Covered by `test_turns_school_board_holds_back_private_speakers`.
3. **Fixed: allowlist words that are surnames.**
   - Where: `dbt_project/macros/meeting_reading_name_filter.sql`, `mr_civic_words()`.
   - The problem: `great` and `next` are surnames, and the list must never hold one. Both were removed.
   - The remaining reply words (Yeah, Aye, Second, Sure, Motion, President, Councilor ...) are not given names. A run still needs a local proof.
   - Fixtures check that "Sure, Randall Pruitt ..." and "President Alexander?" are held back. The existing name-filter fixtures pass.
4. **Accepted (documented, #3116): a lone word opening a turn passes.**
   - Where: `mr_unsafe_capitals`, `opens_ok`.
   - The problem: a capitalised word that opens a sentence before a lower-case word is served, for example "Pruitt told me it was fine." Turns are sentence-sized, so this shape is more common here than in quotes.
   - This is the allowlist rule's known gap, already listed in `meeting-reading-tables.md` and tracked in #3116.
   - It is a lone surname, not a full name. A full name is still held back.
   - A fixture now pins the behaviour so any change is deliberate. The docs name the higher exposure for turns.

### 🔵 Nits / suggestions (Minor)

- **Role mapping is exact.** `mr_turn_role` maps roles like `mayor` or `clerk` to `unknown`, which holds back more official text. Today Pass 2 writes only official, staff, public and a few odd labels (checked on the warehouse), so no change is needed.
- **Unreachable route shadow.** `GET /meeting/by-video/turns` would hit `/{event_meeting_id}/turns` and return 422. It can't be reached, because a video id needs at least 6 characters and "turns" has 5.
- **Turn count wording.** "N speaker turns" counts blocks, where one block is a speaker's run of turns. That matches the usual meaning of a speaker turn. Left as is.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `feat/3090-meeting-turns`, `Closes #3090`, the issue has all four parts. The contract notes were added as a dated comment. |
| Conventional Commits | yes | Co-author trailer on agent commits |
| No fabricated data | yes | Scan above |
| New Python in `packages/` | yes | Nothing in `scripts/` |
| dbt for transformations | yes | All filtering is in dbt. The API only maps roles and applies the existing redaction. |
| Naming | yes | `state_code` and `state` both present; no `dim_`/`fact_` |
| Keys | yes | PK `(video_id, turn_id)`. FK `(video_id, prompt_version)` -> `meeting_reading` (its key is the pair), and `jurisdiction_id` -> `jurisdictions`. Both are enforced in Postgres (checked in `pg_constraint`). |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | |
| Docs | yes | `meeting-headline-links.md` and `meeting-reading-tables.md` updated |
| Telemetry and logging | yes | OpenTelemetry span `meeting-turns`; loguru |
| Tests | yes | dbt fixtures and data tests; pytest for the summary order, turns, school board, 404 and missing tables; vitest for turns versus captions, the fallbacks and the empty state |
| Shared libraries | yes | The `hosting` classification test passes against the worktree code |

## Test Coverage

Run locally on the branch:

- `dbt build --select meeting_reading_turn assert_meeting_reading_turn_filter_fixtures assert_meeting_reading_name_filter_fixtures`: PASS=25.
- pytest on the meeting API tests: 18 passed after the fixes. The wider meeting set gave 114 passed before them.
- `pytest packages/hosting/tests/test_classify_public_2416.py`: 4 passed.
- `ruff check`: no new findings in `api/routes/meetings.py` (33, the same as `main`).
- `npx tsc --noEmit`: passed. The whole vitest suite: 2,401 passed.

`dbt ls --select meeting_reading_turn+` lists only its own tests. Nothing downstream reads it yet.

Not run locally: the Docusaurus build, which CI covers.

## Verdict

**approve-with-nits.** The important findings are fixed or documented. Merge once the required checks are green on the
latest commit.
