---
pr: 1863
branch: fix/1786-related-bill-title-line
title: "fix(stories): state what related bills do without comparing to the title"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 32db5bec92f34069b67f9245dc2b3c92155e785d
verdict: request-changes
---

# PR Review: fix(stories): state what related bills do without comparing to the title

## Summary

Automated review (#648) for PR #1863 on `fix/1786-related-bill-title-line`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/backfill_channel_metadata_from_api.py`
- `packages/scrapers/tests/test_backfill_channel_metadata_from_api.py`
- `web_app/src/components/stance/QuoteCard.test.tsx`
- `web_app/src/components/stance/QuoteCard.tsx`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `32db5bec92f3`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)postgres(ql)?://[^:\s]+:[^@\s]+@…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
