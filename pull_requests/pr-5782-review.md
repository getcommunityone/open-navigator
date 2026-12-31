---
pr: 5782
branch: fix/5777-agenda-only-rows
title: "fix(web_app): agenda-only meetings are short rows, not big picture cards (#5777)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: b9ae0d575547b6661850da1c9cebb4bb3bdf1508
verdict: approve
---

# PR Review: fix(web_app): agenda-only meetings are short rows, not big picture cards (#5777)

## Summary

Automated review (#648) for PR #5782 on `fix/5777-agenda-only-rows`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meeting_browse.py`
- `tests/test_api_place_meeting_list_4605.py`
- `web_app/src/components/feed/FeedPostCard.test.tsx`
- `web_app/src/components/feed/FeedPostCard.tsx`
- `web_app/src/components/feed/posts.ts`
- `web_app/src/components/place/LatestMeetingsList.tsx`
- `web_app/src/components/place/townFrontPage.test.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/utils/latestMeetingRows.ts`
- `web_docs/docs/development/whats-new-recent-meetings.md`

## CI Status

See the PR checks on `b9ae0d575547`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
