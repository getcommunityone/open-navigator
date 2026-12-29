---
pr: 5534
branch: feat/5532-home-first-screen
title: "feat(home): Home follows the prototype: picture card, quotes by topic, tiles, and a feed with two tabs"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 496a16f76beefbc6a0213c2ef414da97c5eef897
verdict: approve-with-nits
---

# PR Review: feat(home): Home follows the prototype: picture card, quotes by topic, tiles, and a feed with two tabs

## Summary

Automated review (#648) for PR #5534 on `feat/5532-home-first-screen`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/follows.py`
- `pull_requests/assets/5533/computer.png`
- `pull_requests/assets/5533/phone.png`
- `pull_requests/assets/5533/picker.png`
- `pull_requests/pr-5533-review.md`
- `tests/db/test_follows_db.py`
- `tests/test_follows_routes.py`
- `web_app/e2e/home-link.check.mjs`
- `web_app/public/home/us-states.svg`
- `web_app/src/components/LocationPickerDialog.tsx`
- `web_app/src/components/MeetingThumbnail.tsx`
- `web_app/src/components/PhoneNav.css`
- `web_app/src/components/PhoneNav.tsx`
- `web_app/src/components/SaveDecisionButton.test.tsx`
- `web_app/src/components/SaveDecisionButton.tsx`
- `web_app/src/components/SiteHeader.profileMenu.test.ts`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/feed/Feed.test.tsx`
- `web_app/src/components/feed/Feed.tsx`
- `web_app/src/components/feed/FeedPostCard.test.tsx`
- `web_app/src/components/feed/FeedPostCard.tsx`
- `web_app/src/components/feed/FeedRails.test.tsx`
- `web_app/src/components/feed/FeedRails.tsx`
- `web_app/src/components/home/HomeHero.oneSearchBox.test.ts`
- `web_app/src/components/home/HomeHero.test.tsx`
- `web_app/src/components/home/HomeHero.tsx`
- `web_app/src/components/home/HomeQuotes.test.tsx`
- `web_app/src/components/home/HomeQuotes.tsx`
- `web_app/src/components/home/HomeTiles.test.tsx`
- `web_app/src/components/home/HomeTiles.tsx`
- `web_app/src/components/home/firstScreenFollow.test.tsx`
- `web_app/src/components/place/MakeMyTown.tsx`
- `web_app/src/components/place/MyTownsRow.tsx`
- `web_app/src/components/place/myTowns.test.tsx`
- `web_app/src/components/reels/ReelsStrip.test.tsx`
- `web_app/src/components/reels/ReelsStrip.tsx`
- `web_app/src/contexts/LocationContext.tsx`
- `web_app/src/contexts/accountTown.ts`
- `web_app/src/data/seo/routes.json`
- …and 24 more

## CI Status

See the PR checks on `496a16f76bee`.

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

**approve-with-nits**
