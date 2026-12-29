---
pr: 5495
branch: feat/5492-home-quotes-row
title: "feat(home): a What people say at meetings row of quotes under the headline (#5492)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 3cbf08bf69e092ef041fd709f547f37b59d5fee7
verdict: approve
---

# PR Review: feat(home): a What people say at meetings row of quotes under the headline (#5492)

## Summary

Automated review (#648) for PR #5495 on `feat/5492-home-quotes-row`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/content_safety.py`
- `api/main.py`
- `api/routes/meeting_quotes.py`
- `tests/test_api_meeting_quotes_5492.py`
- `web_app/src/api/meetingQuotes.test.ts`
- `web_app/src/api/meetingQuotes.ts`
- `web_app/src/components/home/HomeQuotes.test.tsx`
- `web_app/src/components/home/HomeQuotes.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/HomeV9.sectionOrder.test.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_docs/docs/development/rate-limits.md`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `3cbf08bf69e0`.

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
