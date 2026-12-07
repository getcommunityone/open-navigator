---
pr: 2423
branch: fix/2420-explorer-style-drill
title: "fix(home): one continuous Data Explorer style shape map from national to state (#2420)"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: fee6b3cee325240867803bd82d497bf4e03bc3ee
verdict: approve-with-nits
---

# PR Review: fix(home): one continuous Data Explorer style shape map from national to state (#2420)

## Summary

Automated review (#648) for PR #2423 on `fix/2420-explorer-style-drill`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/drill-zoom.check.mjs`
- `web_app/e2e/map-card-place.check.mjs`
- `web_app/e2e/map-taps.check.mjs`
- `web_app/e2e/topic-county-card.check.mjs`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/shapeMeasure.test.ts`
- `web_app/src/components/home/shapeMeasure.ts`
- `web_app/src/components/home/useFlyingFrame.ts`
- `web_app/src/components/home/useHeroStateZoom.ts`
- `web_app/tools/design-lab/screens-2420/desktop-al.png`
- `web_app/tools/design-lab/screens-2420/desktop-in-00.png`
- `web_app/tools/design-lab/screens-2420/desktop-in-01.png`
- `web_app/tools/design-lab/screens-2420/desktop-in-02.png`
- `web_app/tools/design-lab/screens-2420/desktop-in-03.png`
- `web_app/tools/design-lab/screens-2420/desktop-in-04.png`
- `web_app/tools/design-lab/screens-2420/desktop-in-05.png`
- `web_app/tools/design-lab/screens-2420/desktop-in-06.png`
- `web_app/tools/design-lab/screens-2420/desktop-in-07.png`
- `web_app/tools/design-lab/screens-2420/desktop-in-08.png`
- `web_app/tools/design-lab/screens-2420/desktop-in-09.png`
- `web_app/tools/design-lab/screens-2420/desktop-in-strip.png`
- `web_app/tools/design-lab/screens-2420/desktop-national.png`
- `web_app/tools/design-lab/screens-2420/desktop-out-00.png`
- `web_app/tools/design-lab/screens-2420/desktop-out-01.png`
- `web_app/tools/design-lab/screens-2420/desktop-out-02.png`
- `web_app/tools/design-lab/screens-2420/desktop-out-03.png`
- `web_app/tools/design-lab/screens-2420/desktop-out-04.png`
- `web_app/tools/design-lab/screens-2420/desktop-out-05.png`
- `web_app/tools/design-lab/screens-2420/desktop-out-06.png`
- `web_app/tools/design-lab/screens-2420/desktop-out-07.png`
- `web_app/tools/design-lab/screens-2420/desktop-out-08.png`
- `web_app/tools/design-lab/screens-2420/desktop-out-09.png`
- `web_app/tools/design-lab/screens-2420/desktop-out-strip.png`
- `web_app/tools/design-lab/screens-2420/phone-al.png`
- `web_app/tools/design-lab/screens-2420/phone-in-00.png`
- `web_app/tools/design-lab/screens-2420/phone-in-01.png`
- `web_app/tools/design-lab/screens-2420/phone-in-02.png`
- `web_app/tools/design-lab/screens-2420/phone-in-03.png`
- `web_app/tools/design-lab/screens-2420/phone-in-04.png`
- …and 20 more

## CI Status

See the PR checks on `fee6b3cee325`.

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
