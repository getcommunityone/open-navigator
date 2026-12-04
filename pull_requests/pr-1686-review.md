---
pr: 1686
branch: fix/1676-watch-moment-plays-in-page
title: "fix(stories): the watch control plays in the page and only promises a moment it has"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): the watch control plays in the page and only promises a moment it has

## Summary

The PR is the frontend half of #1676. Under each quote on "Who spoke up" a button plays the recording in the page and
reads "Watch this moment" only when a start time is on record. Passage lists show each passage's own words, and the
"officials sided against the public" list says its links open the whole meeting. It works: the tests pass and the
player was opened in a browser against the live API. The start times themselves are still missing from the data, so
every button reads "Watch the meeting" today; the PR says so and leaves the issue open. Nothing blocks the merge.

## Scope of Change

- Files changed: 10 (+226 / -27 before the review fixes), plus this review file
- Areas touched: web_app, web_docs
- Commits:
  - 91b93e3a fix(stories): the watch control plays in the page and only promises a moment it has
  - a follow-up commit with the review fixes below
- Range reviewed: merge base with `main`..91b93e3a

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass on 91b93e3a; re-runs on the head commit |
| Documentation Build (Docusaurus) | pass on 91b93e3a; re-runs on the head commit |
| Backend Tests (Python) | pass on 91b93e3a; re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | pass on 91b93e3a; re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: `npx vitest run` 135 files and 1,152 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed files clean. The `e2e/` checks were not run (they need the local API).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. Test fixtures use `example.test`, "Test S." and a made-up video id, and
  stay in test files.
- Personal data, privacy and data ethics: clean, with one path traced. `RecordList` now prints a passage's
  `speakerName` and `role`. That name is set in one place (`web_app/src/utils/stanceGame.ts:643`, from
  `speaker_display_name`), which the API serves through `first_l()` (`api/routes/data_centers.py:1361`) and which the
  mart nulls for a possible minor (`dbt_project/models/marts/meeting_comment.sql:32`). It is the same value the quote
  card and the map already show, so the list adds a second place for it and no new exposure. Not traced: the
  `meeting_passage_speaker` fallback (`api/routes/data_centers.py:1299`) for minors; it feeds the existing cards too,
  so it isn't new here.
- Destructive or bulky data changes: clean.

## Strengths

- The label can no longer promise a moment it doesn't have: one function (`watchLabel`, `passages.ts`) decides, and
  the link and the player read the same test of "timed".
- The quote in a passage row goes through `highlightSnippet`, with no `dangerouslySetInnerHTML`, and an empty quote
  renders nothing.
- The tests were written first and assert real markup: the button in place of a new-tab link, the label for timed and
  untimed quotes, the fields handed to the player.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. **`web_app/src/components/stance/passages.ts`, fixed on the branch.** A negative start time counted as timed: the
   label read "Watch this moment" while the player started at 0. Verified by a test that failed first. Fix made: a
   start time is on record only at 0 or later; the link, the label and the player all use that test.
2. **`web_app/src/components/stance/SidesBlock.tsx`, fixed on the branch.** `closeVideo` was a new function on each
   render, so the player's effect (`MeetingVideoModal.tsx`, deps `[video, onClose]`) would re-run and move focus if
   the column re-rendered while open. Nothing re-renders it today. Fix made: `useCallback`.
3. **Each `SideColumn` owns a player.** Only one can be open (the dialog is modal), focus returns to the button that
   opened it, and Escape and the story's keys are handled in the capture phase. No change needed.
4. **A non-YouTube link gets `?t=`.** Unchanged behaviour from before this PR.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1676-watch-moment-plays-in-page`; `Refs #1676` (the data half follows and closes it); the issue has the four parts and a dated note with the measured gap |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Match evidence on filtered tiles | Yes | Passage rows show the real quote with the served `<mark>`, rendered by `highlightSnippet` |
| Docs | Yes | `guides/data-stories.md` describes the control; the design page's rule 3 says half built and why |
| Tests | Yes | Each behaviour has a test that failed first |
| Privacy | Yes | See the scan |
| Python, dbt, naming, keys, years, scope label, telemetry | n/a | Frontend and docs only |

## Test Coverage

Unit and rendered tests cover the label rule (timed, untimed, zero, negative), the button and the plain-link fallback,
the player's fields, the passage row's quote and speaker, and the disagreement summary. Checked by hand in a browser:
the player opens with the quote, side and role, and focus is inside it. Not covered: a click test of the button
(the suite renders static markup), phone layout, and the `e2e/` checks.

## Verdict

approve-with-nits. Merge when the required checks are green on the head commit. #1676 stays open for the data half.
