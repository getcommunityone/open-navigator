---
pr: 5990
branch: feat/5988-portal-reels
title: "feat(reels): clips from council videos on a city's own meeting portal (#5988)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: afa4440422951edafa1fe32036d205f646d56bbe
verdict: approve
---

# PR Review: feat(reels): clips from council videos on a city's own meeting portal (#5988)

## Summary

Automated review (#648) for PR #5990 on `feat/5988-portal-reels`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/reels.py`
- `dbt_project/macros/reel_topic_rules.sql`
- `dbt_project/models/intermediate/_schema_int_reel_topic_clip.yml`
- `dbt_project/models/intermediate/int_reel_topic_clip.sql`
- `dbt_project/models/intermediate/int_topic_busiest_minute.sql`
- `tests/test_api_reels_5432.py`
- `tests/test_api_reels_file_clips_5702.py`
- `web_app/src/components/reels/FileReelPlayer.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/reels.test.ts`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `afa444042295`.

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
