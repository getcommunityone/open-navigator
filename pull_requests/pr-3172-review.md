---
pr: 3172
branch: fix/2866-meeting-bodies-match-search
title: "fix(api): /api/meetings/bodies counts only meetings search can list"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: e24162dddfde761a0eb566d1ad297a5da809b532
verdict: approve
---

# PR Review: fix(api): /api/meetings/bodies counts only meetings search can list

## Summary

Automated review (#648) for PR #3172 on `fix/2866-meeting-bodies-match-search`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meeting_browse.py`
- `tests/db/test_meeting_bodies_match_search_2866.py`
- `tests/test_api_meetings_body_type.py`
- `web_app/src/components/BodyFilter.test.tsx`
- `web_app/src/components/BodyFilter.tsx`
- `web_docs/docs/development/meeting-body-filter.md`

## CI Status

See the PR checks on `e24162dddfde`.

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
