---
pr: 5430
branch: feat/5429-feed-home-maps
title: "feat(web_app): home is a feed with followed topics, and the map moves to Maps"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: authoring agent (frontend specialist), self-review; no separate reviewer
head_sha: 620b07ac1330b302b4113946bb9f6320131d8fbd
verdict: approve-with-nits
---

# PR Review: home is a feed, and the map moves to Maps

**Held for owner review: do not merge until the owner says so** (AGENTS.md, "the owner has said to hold").

## Update, header search
Reviewed the added HeaderSearch component and header CSS: URL parameters only, no new data. Officials searches government officials only (types=leaders), never private people. Seen at 900, 1200 and 1440px.

## Summary
Home becomes a feed filtered by the reader's follows; the data map and Data Stories move to `/maps`. Frontend and one doc
page only. Unit tests, typecheck, both builds and the CI axe walk pass locally. Cards, follows and images were not seen
against real data.

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. Test stand-ins stay in tests. Text shown on cards comes from fields the API already redacts (`TEXT_FIELDS`).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None found. The owner still has to see it with real data.
### 🔵 Nits / suggestions (Minor)
- `components/feed/Feed.tsx`: "Show more" hides when a followed list loses items to de-duplication or to records with no
  passage, even if older meetings remain.
- `components/feed/Feed.tsx`: one request per followed topic or place, with no cap.
- Analyzed meetings on the meeting list carry no start second, so their cards say "Watch meeting", not a time.

## Test Coverage
Feed filtering (`utils/feed.test.ts`, `components/feed/Feed.test.tsx`), card building (`posts.test.ts`), `/maps` and old
links (`MapsPage.test.tsx`, `HomeV9.sectionOrder.test.ts`), header items. `npx vitest run`, `npx tsc --noEmit`,
`npm run build` (web_app, web_docs), `e2e/a11y.e2e.ts --grep axe:`. Python SEO tests not run here (test environment
lacks dependencies); CI skipped Backend Tests because no backend file changed.

## Verdict
approve-with-nits. Merge only on the owner's word.
