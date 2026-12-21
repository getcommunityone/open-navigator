---
verdict: approve
author: jcbowyer
issue: 5049
---

# PR #5050 Review

- **issue:** #5049 (Refs #5044)
- **branch:** `feat/5049-home-town-news`

## Checks

- **Scope & correctness:** Minimal UI change across 5 files. Adds `fetchStateNews` and `useStateNews`, renders `LatestNews` on `HomeYourTown`, and falls back to state-level news on both `HomeYourTown` and `TownFrontPage` only after `usePlaceNews` succeeds with 0 direct matches.
- **Neutrality & accuracy:** State fallback is explicitly labeled `{state_code} news` with a plain subtitle ("No stories matched {place.name} directly yet. Recent stories from across {state_code}:"), never mislabeling suburban/county stories as city stories.
- **Privacy:** Reuses existing `GET /api/news` endpoint with no new storage or fields; all privacy/name gates remain enforced server-side.
- **Tests:** `npx vitest run src/pages/town/town.test.tsx` (52/52 passed) and `npx tsc --noEmit` (0 errors).

## Nits

None.
