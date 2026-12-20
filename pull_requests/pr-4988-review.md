---
pr: 4988
branch: feat/4987-publisher-favicon
title: "feat(news): show publisher favicon with monogram fallback on PlaceNewsList cards (#4987)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (Antigravity)
verdict: approve
---

# PR Review: feat(news): show publisher favicon with monogram fallback on PlaceNewsList cards (#4987)

## Summary

Per owner decision (Option B, 2026-12-20), renders a direct publisher favicon (`https://<host>/favicon.ico`) next to the publisher name in `PlaceNewsList` cards using `referrerPolicy="no-referrer"`, `loading="lazy"`, and automatic fallback to the monogram badge on load error. Search-only pasted stories (`url_kind === 'search'`) stay monogram-only. No logo files are downloaded, cached, or stored in the repo or on our servers.

## Scope of Change

- `web_app/src/components/place/PlaceNewsList.tsx`
- `web_app/src/components/place/PlaceNewsList.test.tsx`

## Verification

- `npx vitest run src/components/place/PlaceNewsList.test.tsx`: 3 passed.
- `npx tsc --noEmit`: 0 errors.

## Scans

- **Secrets:** none.
- **Fabricated data:** none.
- **Personal data:** none (`referrerPolicy="no-referrer"` avoids leaking referrer headers).
- **Destructive data changes:** none.

## Findings

### 🔴 Blocking

None.

### 🟡 Nits

None.
