---
pr: 1703
branch: fix/1698-over-time-map-play-touch
title: "fix(stories): the Over time timeline shows its map on a phone, waits for Play and has touch-size controls"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 376aabe9140569a3bbe054104674155627cfe456
verdict: approve
---

# PR Review: fix(stories): the Over time timeline shows its map on a phone, waits for Play and has touch-size controls

## Summary

Automated review (#648) for PR #1703 on `fix/1698-over-time-map-play-touch`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/SitesTimelinePanel.css`
- `web_app/src/components/stance/SitesTimelinePanel.test.tsx`
- `web_app/src/components/stance/SitesTimelinePanel.tsx`
- `web_app/src/components/stance/StoryScreenFrame.tsx`
- `web_app/src/components/stance/useScreenFit.ts`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/utils/siteTimeline.test.ts`
- `web_app/src/utils/siteTimeline.ts`
- `web_docs/docs/development/site-usability-refactor-design.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `376aabe91405`.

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
