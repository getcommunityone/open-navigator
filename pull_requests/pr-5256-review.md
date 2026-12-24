---
pr: 5256
branch: feat/5254-data-centers-topic-site
title: "feat(web): data centers topic site with its own front page and menu, behind a switch"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 29dc94914df661fe7952ee059b0d86b5d4c8fd14
verdict: approve
---

# PR Review: feat(web): data centers topic site with its own front page and menu, behind a switch

## Summary

Automated review (#648) for PR #5256 on `feat/5254-data-centers-topic-site`. Heuristic rubric scans ran on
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
- `web_app/.env.example`
- `web_app/src/App.tsx`
- `web_app/src/components/stance/ActiveScreen.tsx`
- `web_app/src/components/stance/StoryScreenFrame.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/UpcomingPanel.tsx`
- `web_app/src/components/stance/useStoryScreens.ts`
- `web_app/src/components/topic-site/TopicSiteFrame.test.tsx`
- `web_app/src/components/topic-site/TopicSiteFrame.tsx`
- `web_app/src/components/topic-site/TopicSiteTown.tsx`
- `web_app/src/lib/storyShareUrl.ts`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/DataStorySite.test.tsx`
- `web_app/src/styles/stance.css`
- `web_app/src/topicSites/topicSites.test.ts`
- `web_app/src/topicSites/topicSites.ts`
- `web_app/src/vite-env.d.ts`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/topic-sites.md`

## CI Status

See the PR checks on `29dc94914df6`.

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
