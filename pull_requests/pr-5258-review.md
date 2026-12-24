---
pr: 5258
branch: feat/5257-license-plate-topic-site
title: "feat(web_app): license plate cameras get their own topic site, off by default"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: c13b38ccab0161c8751cc8f836cba5a371239ca2
verdict: approve-with-nits
---

# PR Review: feat(web_app): license plate cameras get their own topic site, off by default

## Summary

Automated review (#648) for PR #5258 on `feat/5257-license-plate-topic-site`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.gitattributes`
- `pull_requests/assets/new-layout/5254/calendar.png`
- `pull_requests/assets/new-layout/5254/decisions.png`
- `pull_requests/assets/new-layout/5254/front.png`
- `pull_requests/assets/new-layout/5254/latest.png`
- `pull_requests/assets/new-layout/5254/map.png`
- `pull_requests/assets/new-layout/5254/old-link.png`
- `pull_requests/assets/new-layout/5254/outcomes.png`
- `pull_requests/assets/new-layout/5254/sites.png`
- `pull_requests/assets/new-layout/5254/town.png`
- `pull_requests/assets/new-layout/5254/voices.png`
- `pull_requests/assets/new-layout/5254/who-decides.png`
- `pull_requests/assets/new-layout/5257/ask.png`
- `pull_requests/assets/new-layout/5257/file.png`
- `pull_requests/assets/new-layout/5257/front.png`
- `pull_requests/assets/new-layout/5257/laws.png`
- `pull_requests/assets/new-layout/5257/map.png`
- `pull_requests/assets/new-layout/5257/old-link.png`
- `pull_requests/assets/new-layout/5257/outcomes.png`
- `pull_requests/assets/new-layout/5257/state.png`
- `pull_requests/assets/new-layout/5257/town.png`
- `pull_requests/assets/new-layout/5257/votes.png`
- `pull_requests/pr-5256-review.md`
- `web_app/.env.example`
- `web_app/src/App.tsx`
- `web_app/src/components/stance/ActiveScreen.tsx`
- `web_app/src/components/stance/NonprofitsPanel.tsx`
- `web_app/src/components/stance/StoryScreenFrame.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/UpcomingPanel.tsx`
- `web_app/src/components/stance/useStoryScreens.ts`
- `web_app/src/components/topic-site/TopicSiteFrame.test.tsx`
- `web_app/src/components/topic-site/TopicSiteFrame.tsx`
- `web_app/src/components/topic-site/TopicSitePage.tsx`
- `web_app/src/components/topic-site/TopicSiteState.tsx`
- `web_app/src/components/topic-site/TopicSiteTown.tsx`
- `web_app/src/lib/storyShareUrl.ts`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/DataStorySite.test.tsx`
- `web_app/src/pages/TopicStory.tsx`
- …and 7 more

## CI Status

See the PR checks on `c13b38ccab01`.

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
