---
pr: 1765
branch: fix/1724-over-time-map-phone
title: "fix(stories): on a phone the Over time map is as tall as the room allows, and a site is at least 6px wide"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 9f02d9218a17d635c5c86766bf2c35c4f0f0dc43
verdict: approve
---

# PR Review: fix(stories): on a phone the Over time map is as tall as the room allows, and a site is at least 6px wide

## Summary

Automated review (#648) for PR #1765 on `fix/1724-over-time-map-phone`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/over-time-phone.check.mjs`
- `web_app/src/components/stance/SitesTimelinePanel.css`
- `web_app/src/components/stance/SitesTimelinePanel.tsx`
- `web_app/src/components/stance/StoryScreenFrame.tsx`
- `web_app/src/components/stance/fitZoom.test.ts`
- `web_app/src/components/stance/fitZoom.ts`
- `web_app/src/components/stance/useScreenFit.ts`
- `web_app/src/styles/stance.css`
- `web_app/src/utils/siteTimeline.test.ts`
- `web_app/src/utils/siteTimeline.ts`
- `web_docs/docs/development/site-usability-refactor-design.md`
- `web_docs/docs/development/story-vote-direction-and-phone-fit.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `9f02d9218a17`.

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
