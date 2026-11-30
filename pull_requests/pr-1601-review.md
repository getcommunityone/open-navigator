---
pr: 1601
branch: feat/1136-official-action-map-v2
title: "feat(stories): grey no-comment meetings show what officials did, no-item meetings can leave the maps, and cards name the related bill"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: github-actions
head_sha: 26cff9506f7f19bcfe4cc51ecdf3e79897a0d19a
verdict: approve
---

# PR Review: feat(stories): grey no-comment meetings show what officials did, no-item meetings can leave the maps, and cards name the related bill

## Summary

Automated review (#648) for PR #1601 on `feat/1136-official-action-map-v2`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `api/routes/topic_related_bills.py`
- `dbt_project/contracts/data_center_meeting_lean.odcs.yaml`
- `dbt_project/models/marts/_schema_data_center_meeting_lean.yml`
- `dbt_project/models/marts/data_center_meeting_lean.sql`
- `tests/test_api_data_center_meeting_mentions.py`
- `tests/test_api_data_center_positions.py`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/storyColors.test.ts`
- `web_app/src/components/home/storyColors.ts`
- `web_app/src/components/stance/QuoteCard.css`
- `web_app/src/components/stance/QuoteCard.test.tsx`
- `web_app/src/components/stance/QuoteCard.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryDotMap.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/stanceGame.ts`
- `web_app/src/utils/topicPositions.test.ts`
- `web_app/src/utils/topicPositions.ts`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `26cff9506f7f`.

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
