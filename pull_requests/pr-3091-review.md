---
pr: 3091
branch: fix/3089-hover-video-fold
title: "fix(home): hover video in the first screen, KPI rows three to a line, a No video box when there's no recording"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: b82a2c206f91b1099b6ca3b97cb823d8beae30ee
verdict: approve
---

# PR Review: fix(home): hover video in the first screen, KPI rows three to a line, a No video box when there's no recording

## Summary

Automated review (#648) for PR #3091 on `fix/3089-hover-video-fold`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.css`
- `web_app/src/components/home/HomeOutcomesScroller.test.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/homeTopicFacts.test.ts`
- `web_app/src/components/stance/QuoteCard.css`
- `web_app/src/components/stance/QuoteCard.test.tsx`
- `web_app/src/components/stance/QuoteCard.tsx`
- `web_docs/docs/guides/data-stories-changes/2026-12-08-2609-quote-card-layout.md`
- `web_docs/docs/guides/data-stories-changes/2026-12-10-3089-hover-video-in-first-screen.md`

## CI Status

See the PR checks on `b82a2c206f91`.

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

## Agent review (`/pr-review`, rubric pass)

- **No fabricated data:** the placeholder is text only ("No video of this meeting" / "No video to show"), with no stand-in thumbnail, and the tests assert no `<img>` or `<iframe>`. Every KPI value still comes from the existing queries; only the layout changes.
- **Home numbers card stays (#2630):** all seven rows render in the grid, which a test asserts. Hovering changes only the reading. Nothing is laid over the video or the map.
- **Scope:** the grid applies only to `HomeDataStories`' two text-column uses. `topicMapProps` (the drilled card beside the map) keeps its single-column rows. The `header` variant of `QuoteCard` is untouched.
- **New element on home:** the placeholder box was asked for by the owner (2026-12-10). It takes the video's place and adds no new row.
- **Privacy:** speaker handling is unchanged.
- 🔵 Nit: the KPI values load slowly on a cold dev server, so "—" shows for a few seconds. That was already true before this change.

verdict (agent): approve-with-nits
