---
pr: 4530
branch: fix/4526-topic-meetings-comment-scope
title: "perf(api): topic meetings filter school meetings once before joining comments (#4526)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 1d31c0330737b6a9646ff95fa8b957f0fd5714ab
verdict: approve-with-nits
---

# PR Review: topic meetings school filter once (#4526)

## Summary

The slow request behind the stuck short-term rental story is named: `GET /api/topics/100003/meetings?sort=people`,
51–57 s. The cause is a nested loop that re-ran two regexes over 14,729 links per comment row. The filter moves into a
materialized `com_scope`, and both queries drop to about 0.7 s.

## Checks

- Same results: the counts row diffs equal against main, and the first page's 8 meetings and commenter counts are equal.
- A test pins the query shape. The topic tests pass (408).

## Rules

- No change to who is shown: the same school-board filters on the meeting side and the comment side, minors excluded,
  "First L." labels unchanged.
- No new names; docs updated in `topic-stories.md`.

## Nits

- The release review pack runs only against the restarted local API, so the last Done-when line is checked after the
  merge.
- The underlying misestimate (1 expected comment row) could hit other comment joins. Extended statistics on
  `meeting_comment` are a possible follow-up if another one shows up.
