---
pr: 5253
branch: feat/5252-search-help-events
title: "feat(search): start on the page's topic and place, and find public help and events"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 7b22d55abe0b6dee6537cf77526dad45ff858f68
verdict: approve
---

# PR Review: feat(search): start on the page's topic and place, and find public help and events

## Summary

Automated review (#648) for PR #5253 on `feat/5252-search-help-events`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.gitattributes`
- `api/content_safety.py`
- `api/routes/local_events.py`
- `api/routes/search.py`
- `api/routes/search_help_events.py`
- `pull_requests/assets/new-layout/5252/events.png`
- `pull_requests/assets/new-layout/5252/start.png`
- `pull_requests/assets/new-layout/5252/topic-help.png`
- `tests/test_api_search_dates_4268.py`
- `tests/test_api_search_help_events_5252.py`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/search/ListingResults.test.tsx`
- `web_app/src/components/search/ListingResults.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/searchTabState.ts`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_app/src/utils/headerPlace.test.ts`
- `web_app/src/utils/headerPlace.ts`
- `web_app/src/utils/resultGroups.ts`
- `web_app/src/utils/searchDates.ts`
- `web_docs/docs/development/search-help-and-events.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/guides/unified-search.md`

## CI Status

See the PR checks on `7b22d55abe0b`.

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

**approve**
