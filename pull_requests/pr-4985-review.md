---
pr: 4985
branch: feat/4984-news-card-layout
title: "feat(news): redesign PlaceNewsList cards with publisher monogram and author slot (#4984)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (Antigravity)
verdict: approve
---

# PR Review: feat(news): redesign PlaceNewsList cards with publisher monogram and author slot (#4984)

## Summary

Redesigns `PlaceNewsList` into a clean card layout with a publisher monogram badge, readable linked headline, date + optional `· By <author>` footer, and Internet Archive saved-copy link. Adds optional `NewsItem.author?: string | null` in `web_app/src/api/news.ts`. Avoids copying or hotlinking third-party publisher logos until legal review confirms trademark/copyright/ToS reuse.

## Scope of Change

- `web_app/src/api/news.ts`
- `web_app/src/components/place/PlaceNewsList.tsx`
- `web_app/src/components/place/PlaceNewsList.test.tsx`

## Verification

- `npx vitest run src/components/place/PlaceNewsList.test.tsx`: 3 passed.
- `npx tsc --noEmit`: 0 errors.

## Scans

- **Secrets:** none.
- **Fabricated data:** none.
- **Personal data:** none (journalist bylines are public-role attribution; optional slot only, currently empty).
- **Destructive data changes:** none.
- **Legal/logos:** uses a monogram badge rather than third-party logo/favicon images.

## Findings

### 🔴 Blocking

None.

### 🟡 Nits

None.
