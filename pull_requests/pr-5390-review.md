---
pr: 5390
branch: feat/5385-one-page-home
title: "feat(web_app): one-page Home without the map, National as Data Stories, and explorer map fixes"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: e8510ded7e8b85c4ef951e9555c1c76c56c7ecc2
verdict: approve-with-nits
---

# PR Review: feat(web_app): one-page Home without the map, National as Data Stories, and explorer map fixes

## Summary

Automated review (#648) for PR #5390 on `feat/5385-one-page-home`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `pull_requests/assets/new-layout/5385/home-1440.png`
- `pull_requests/assets/new-layout/5385/home-390.png`
- `pull_requests/assets/new-layout/5385/home-768.png`
- `pull_requests/pr-5390-review.md`
- `tests/test_api_topic_question_counts_5385.py`
- `web_app/e2e/home-link.check.mjs`
- `web_app/e2e/home-topic-landing.check.mjs`
- `web_app/e2e/story-flow.check.mjs`
- `web_app/public/images/us-income-map.webp`
- `web_app/src/api/newsletter.ts`
- `web_app/src/api/shelters.ts`
- `web_app/src/components/FollowTargetButton.tsx`
- `web_app/src/components/HeaderPlaceScope.test.tsx`
- `web_app/src/components/HeaderPlaceScope.tsx`
- `web_app/src/components/NewsletterSignup.test.tsx`
- `web_app/src/components/NewsletterSignup.tsx`
- `web_app/src/components/PhoneNav.css`
- `web_app/src/components/PhoneNav.tsx`
- `web_app/src/components/PlaceScopeToggle.test.tsx`
- `web_app/src/components/PlaceScopeToggle.tsx`
- `web_app/src/components/ScrollToTop.tsx`
- `web_app/src/components/SiteHeader.profileMenu.test.ts`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/TopicThingCount.tsx`
- `web_app/src/components/explorer/MeetingTopicView.tsx`
- `web_app/src/components/home/HomeAbout.tsx`
- `web_app/src/components/home/HomeHero.test.tsx`
- `web_app/src/components/home/HomeHero.tsx`
- `web_app/src/components/home/HomeYourTown.test.tsx`
- `web_app/src/components/home/HomeYourTown.tsx`
- `web_app/src/components/home/NationalDataStories.tsx`
- `web_app/src/components/home/firstScreenFollow.test.tsx`
- `web_app/src/components/home/round35Heading.test.ts`
- `web_app/src/components/search/AllResults.tsx`
- `web_app/src/components/search/SearchQuestions.tsx`
- `web_app/src/components/search/SearchSection.test.tsx`
- `web_app/src/components/search/SearchSection.tsx`
- `web_app/src/hooks/useSectionReached.test.ts`
- …and 20 more

## CI Status

See the PR checks on `e8510ded7e8b`.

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
