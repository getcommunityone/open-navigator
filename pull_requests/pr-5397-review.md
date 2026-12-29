---
pr: 5397
branch: fix/5383-zero-sides-came-up-shade
title: "fix(web_app): shade explorer map by came-up share when all side counts are zero (#5383)"
author: owner
reviewed_at: 2026-12-26
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: fix(web_app): shade explorer map by came-up share when all side counts are zero (#5383)

## Summary
Fixes the flat `0.0% to 0.0%` explorer meeting map (`MeetingTopicView.tsx`) when a side measure (`for`, `against`, `both`) is 0% in every qualifying area, building directly on `recordedCountyShares` merged in #5390 (`a6e015054`). Shades by came-up share of recorded meetings instead, updates the title/legend/caption to say no public speaker took that side in the meetings read, suppresses the misleading `#1 of N` hover badge, and keeps real zero side counts in both hover details and `MeetingFigures`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. `MeetingTopicView.test.tsx` renders with `renderToStaticMarkup`, so React emits a harmless `useLayoutEffect` SSR warning from React Router in test stderr; behavior and assertions are deterministic and pass cleanly.

## Verification
- `npx tsc --noEmit` → exit `0`.
- `npx vitest run src/components/explorer/MeetingTopicView.test.tsx` → `3 passed in 648ms` (covers county drill fallback, national fallback, and non-zero normal shading).
- GitHub Actions checks pending at review commit time.

## Scans
- Secrets: clean.
- Privacy / personal data: clean (synthetic test fixtures only).
- Fabricated data / nonprofit neutrality: clean (keeps real zeros and says no public speaker took that side in the meetings read).

## Verdict
approve-with-nits.
