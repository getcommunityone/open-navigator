---
pr: 4950
branch: fix/4948-search-internal-meeting-links
title: "fix(search): open internal meeting detail page instead of YouTube"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: f4b7af6f229c72b6af964a7dfae46339943c02ee
verdict: approve
---

# PR Review: fix(search): open internal meeting detail page instead of YouTube

## Summary

Automated review (#648) for PR #4950 on `fix/4948-search-internal-meeting-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search_postgres.py`
- `tests/test_search_meeting_links_4948.py`
- `web_app/src/pages/UnifiedSearch.tsx`

## CI Status

See the PR checks on `f4b7af6f229c`.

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
