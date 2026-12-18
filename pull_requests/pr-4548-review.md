---
pr: 4548
branch: feat/3128-care-locations-ui
title: "feat(health): Care locations map draws hospitals beside health centers (#3128)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 57f917a66bbd1eca892a1c81eb13a29a3a833049
verdict: approve-with-nits
---

# PR Review: Care locations map (#3128, UI; #3136 card line)

## Summary

The Access to health care locations layer becomes Care locations and draws hospitals beside health centers, each kind
in its own colour and shape, with both credits; the state route counts hospitals; a hospital's popup shows its CMS ER
figure after the 911 line.

## Checks

- API route tests 14 pass; vitest 1,144 pass across stance, home and TopicStory; `tsc` clean; types regenerated.
- Visual check on the local warehouse (Alabama): both marks, both key rows, the two-kind line.

## Rules

- ChartFrame rule: the key names every kind drawn and only those; colours come from one constant per kind.
- "One thing at a time": still one locations layer, picked by the reader; `?layer=health` keeps working.
- No fabricated data: counts and ER figures come from the API; no figure, no ER words, never 0. The ER figure is
  never called live; the period is always shown and the 911 line comes first.
- New colour avoids the side colours (teal, red) and other layers' colours; 6.3:1 contrast.
- Docs updated in the same PR.

## Nits

- Code comments in `HomeShapeMap.tsx` and `StoryCountyMap.tsx` still say "Health center locations" (comments only).
