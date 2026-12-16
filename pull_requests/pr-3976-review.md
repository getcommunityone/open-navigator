---
pr: 3976
branch: fix/1261-comment-length-report
title: "docs(comments): report the 2026 data-center comment length after the speaker split"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve
---

# PR Review: docs(comments): report the 2026 data-center comment length after the speaker split

## Summary

The speaker split in segmenter 1.3.0 is already on main. This pull request only updates `web_docs/docs/development/data-center-comment-level.md` so the page stops treating the 2026-11-27 average of 722 words as the current length. The December measurement is 2,504 comments, 939,221 words, average 375.1 words, and every one of those rows is segmenter 1.3.0. The page says the December set is larger than the November set, so the two averages are not a paired recount. Verdict is approve.

## Scope of Change

- Files changed: 1 (+18 / −6)
- Areas touched: web_docs
- Commits: `9bd0e6bff` docs(comments): report the 2026 data-center comment length after the speaker split
- Range reviewed: `d4b945d16..9bd0e6bff`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | not reported at review time |
| Documentation Build | not reported at review time |
| Backend Tests | not reported at review time |
| API Types | not reported at review time |
| PR conventions | not reported at review time |

One `gh pr view` follows this review. If those checks are still queued, the pull request stays open.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The diff is one documentation page. No keys, tokens, or credentialed URLs.
- Fabricated data: clean. 722 words, about 2,300 comments, and 1.66 million words are the figures already published for the 2026-11-27 measurement. 2,504 comments, 939,221 words, and the 375.1 average were read on 2026-12-15 from `public.data_center_comment` for meeting dates in 2026. The join to `gold.meeting_comment` showed `segmenter_version` 1.3.0 on all 2,504 rows. The dollar table is left as the November estimate and the page says it is not restated.
- Personal data: clean. No names, quotes, or addresses were added.
- Privacy and data ethics: clean. The page still says a speaker with no `>>` and no hand-off can remain in the previous comment.
- Destructive or bulky data changes: clean. No warehouse write, no cache delete, no new data file.

## Strengths

- The before and after lengths are labeled with their dates and segmenter versions.
- The page says the December count is not a recount of the same meetings.
- The boundary list now matches `split_points` in `comment_segments.py`: a `>>` mark, a later introduction, or a chair hand-off, with at least 30 words on both sides.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

None.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/1261-comment-length-report`. Description says `Closes #1261`. The issue has Problem, Done when, Contract, and Read first. |
| Conventional Commits | Pass | `docs(comments): report the 2026 data-center comment length after the speaker split` |
| No fabricated data | Pass | New figures are the warehouse query above. Older figures stay attributed to 2026-11-27. |
| New Python in `packages/` | Pass | No Python added. |
| dbt for transformations | Pass | No SQL change. |
| Naming | Pass | No new columns. |
| Keys | Pass | No new model. |
| Calendar years | Pass | 2026 is a label in prose. No new year column. |
| Scope label matches filter | Pass | No filter UI. |
| Match evidence on filtered tiles | Pass | No tiles. |
| Docs | Pass | Existing page under `web_docs/docs/development/`, frontmatter already present. |
| Telemetry and logging | Pass | No service change. |
| Tests | Pass | No behavior change in this commit. The split is already covered by `test_caption_turn_marker_inside_a_comment_splits_two_speakers`. |
| Shared libraries | Pass | No package change. |

## Test Coverage

No test was added. The segmenter behavior this page describes shipped earlier and has a regression test. This commit records the warehouse average. Documentation Build is the check that applies.

## Verdict

approve. Nothing must change before merge. Merge only after the required checks are green on this head.
