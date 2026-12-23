---
pr: 5142
branch: fix/5136-data-centers-page-count
title: "fix(data-centers): count the same meetings as the map on the Data Centers page"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: e7a8ccc63682ed2989375c4a93abbca562c4965b
verdict: approve
---

# PR Review: fix(data-centers): count the same meetings as the map on the Data Centers page

## Summary

Automated review (#648) for PR #5142 on `fix/5136-data-centers-page-count`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `tests/test_api_data_center_meeting_mentions.py`
- `web_app/src/utils/dataStory.ts`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `e7a8ccc63682`.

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
