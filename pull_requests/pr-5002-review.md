---
pr: 5002
branch: fix/5001-quieter-archive-link
title: "fix(news): tone down misleading Internet Archive link on news cards (#5001)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: antigravity
verdict: approve
---

# PR Review: fix(news): tone down misleading Internet Archive link on news cards (#5001)

## Summary

Replaces the prominent teal `"Saved copy at the Internet Archive"` link on every `PlaceNewsList` card with a quiet, right-aligned muted `Archived` link carrying accurate `title` and `aria-label` text noting that it links to the Internet Archive snapshot of the homepage where the headline appeared.

## Scope of Change

- `web_app/src/components/place/PlaceNewsList.tsx`
- `web_app/src/components/place/PlaceNewsList.test.tsx`

## Verification

- `vitest run src/components/place/PlaceNewsList.test.tsx`: 6 passed.

## Scans

- **Secrets:** none.
- **Fabricated data:** none.
- **Personal data:** none.
- **Destructive data changes:** none.
- **Nonprofit neutrality:** unaffected.

## Findings

### Blocking
- None.

### Important
- None.

### Nits
- None.
