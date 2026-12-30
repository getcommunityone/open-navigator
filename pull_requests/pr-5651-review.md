---
pr: 5651
branch: feat/5633-local-first
title: "feat(web_app): Home, a town's page and Maps start with the reader's own officials and state"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: bd6b096e6ecf07d19c22443f6588e42ab0c12ac9
verdict: approve
---

# PR Review: feat(web_app): Home, a town's page and Maps start with the reader's own officials and state

## Summary

Automated review (#648) for PR #5651 on `feat/5633-local-first`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meeting_quotes.py`
- `tests/test_api_meeting_quotes_5492.py`
- `web_app/src/api/meetingQuotes.test.ts`
- `web_app/src/api/meetingQuotes.ts`
- `web_app/src/components/SiteHeader.profileMenu.test.ts`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/feed/Feed.test.tsx`
- `web_app/src/components/feed/Feed.tsx`
- `web_app/src/components/feed/FeedRails.test.tsx`
- `web_app/src/components/feed/HomeFeed.tsx`
- `web_app/src/components/home/HomeQuotes.test.tsx`
- `web_app/src/components/home/HomeQuotes.tsx`
- `web_app/src/components/home/HomeTalking.test.tsx`
- `web_app/src/components/home/HomeTalking.tsx`
- `web_app/src/components/home/HomeTiles.test.tsx`
- `web_app/src/components/place/OfficialVotes.tsx`
- `web_app/src/components/place/VotesCard.test.tsx`
- `web_app/src/components/place/VotesCard.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/HomeV9.sectionOrder.test.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/utils/dataExplorerPaths.test.ts`
- `web_app/src/utils/dataExplorerPaths.ts`
- `web_app/src/utils/feed.test.ts`
- `web_app/src/utils/feed.ts`
- `web_docs/docs/development/home-decisions-first.md`
- `web_docs/docs/development/officials-votes.md`
- `web_docs/docs/development/rate-limits.md`
- `web_docs/docs/development/top-navigation-decision.md`

## CI Status

See the PR checks on `bd6b096e6ecf`.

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
