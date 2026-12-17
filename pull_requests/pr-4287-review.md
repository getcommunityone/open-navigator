---
pr: 4287
branch: fix/4282-topic-result-links
title: "fix(search): topic results open their decision or meeting, not Page Not Found"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 3c4d2b768fda7572cb909c068ebb863d11652b6b
verdict: approve
---

# PR Review: fix(search): topic results open their decision or meeting, not Page Not Found

## Summary

Automated review (#648) for PR #4287 on `fix/4282-topic-result-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/event_topics.py`
- `api/routes/search_postgres.py`
- `tests/db/test_topic_links_4282.py`
- `tests/test_api_in_site_links_4282.py`
- `web_app/src/App.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/TopicLinkRedirect.test.tsx`
- `web_app/src/pages/TopicLinkRedirect.tsx`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `3c4d2b768fda`.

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
