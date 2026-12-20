---
pr: 4861
branch: docs/3035-comment-layer-gaps
title: "docs(comments): re-measure topic map comment coverage gaps (#3035)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: reviewer
head_sha: 881c3f25c
verdict: approve-with-nits
---

# PR Review: docs(comments): re-measure topic map comment coverage gaps (#3035)

## Summary

Updates `web_docs/docs/development/topic-map-public-comment.md` (`## Known limits`) with a
read-only 2026-12-19 warehouse re-measurement of topic map public-comment coverage (post
`#2982`) and status for all seven `#3035` input gaps. Keeps `#3035` open (`Refs #3035`).

## Scope of Change

- `web_docs/docs/development/topic-map-public-comment.md`

## CI Status

All 12 reported arithmetic sums verified exact (`75,352`, `4,872`, `1,328`, `65,627`,
`13,728`, `13,756`, `51,899`, `310,872`, `8,467`), and `int_meeting_comment__flags.sql`
confirmed `materialized='table'` on `origin/main`. CI watch re-run on the review commit.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- Item 6 notes that `#2983` tracks the restored Jev table rather than stable speaker/comment
  IDs on re-split; consider filing an `action-item` issue for stable IDs on re-split if none
  exists yet.

## Verdict

**approve-with-nits**
