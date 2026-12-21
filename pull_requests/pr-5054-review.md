---
verdict: approve
author: jcbowyer
issue: 5053
---

# PR #5054 Review

- **issue:** #5053 (Refs #5044, #5049)
- **branch:** `feat/5053-mix-news-top-stories`

## Checks

- **Scope & correctness:** Small, focused UI change across 6 files. Adds `NewsStoryCard` with a distinct amber dash kicker linking to `/news/:newsStoryId`, mixes the lead news story into slot 2 (top-right, above the fold) of `TopStories` on both `HomeYourTown` and `TownFrontPage`, and falls back to the monogram badge when a publisher favicon returns `naturalWidth === 0`.
- **Neutrality & accuracy:** State-level fallback keeps its honest `{state_code} news` label on both the card kicker and the subtitle.
- **Privacy:** Reuses existing `GET /api/news` items and `/news/:newsStoryId` route; no new data stored or exposed.
- **Tests:** `npx vitest run src/pages/town/town.test.tsx` (53/53 passed) and `npx tsc --noEmit` (0 errors).

## Nits

None.
