---
pr: 2062
branch: fix/1603-home-official-action-filter-scope
title: "fix(home): filter per-state official_action counts by site and strength on meeting-mentions"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: ad0f4880b7c459d70e2243ff3f7583da9353cfff
verdict: approve
---

# PR Review: fix(home): filter per-state official_action counts by site and strength on meeting-mentions

## Summary

Automated review (#648) for PR #2062 on `fix/1603-home-official-action-filter-scope`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `tests/test_api_data_center_meeting_mentions.py`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/storyColors.test.ts`
- `web_app/src/components/home/storyColors.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `ad0f4880b7c4`.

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
