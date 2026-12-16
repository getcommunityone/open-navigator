---
pr: 4048
issue: 4044
branch: fix/4044-location-cluster-key
title: "fix(map): job center and shelter map keys stop naming data center sites"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: claude (nightly self-patch, self-review)
verdict: approve-with-nits
---

# PR Review: fix(map): job center and shelter map keys stop naming data center sites

Closes #4044. Frontend only: `siteMarkers.ts`, `HomeShapeMap.tsx`, one new test file, one dated docs line.

## Done when, line by line
- The Job centers key has one grouped-pins entry, and it says job centers: ✅ tested (`locationClusterKey4044.test.ts`).
- The Shelters key has one grouped-pins entry, and it says shelters: ✅ tested.
- The Data centers key is unchanged: ✅ tested. The default argument is still `CLUSTER_KEY`, and the existing `siteLayer2792.test.ts` still passes.
- A test covers all three: ✅. On main's `siteLayerKey` it fails 3 of 4.

## Rubric
- 🔴 Blocking: none. There's no data, API or privacy surface, and every key label comes from the existing constants.
- 🟡 Should fix: none.
- Chart legend rule (`chart-title-and-legend-rule.md`): the change brings the key in line with what is drawn.
- Docs: dated line in `web_docs/docs/guides/data-stories.md`.

## Nits
- Small behaviour change: the job or shelter grouped entry used to show whenever more than one pin was drawn. It now shows only when pins are actually grouped, matching the data center layer. This is the right behaviour, and the PR body says so.
- The wiring in `HomeShapeMap.tsx` itself has no component test. The pure helpers it calls are tested.
- The 2 eslint errors (`_sx`/`_sy` at `siteMarkers.ts:259`) predate this PR.

## Not verified
- The page was not viewed in a browser.
