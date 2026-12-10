---
pr: 2981
branch: feat/2980-openpublica-dc-comment-count
title: "feat(data-centers): count Open Publica public comments with the YouTube ones on the story and map"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 433cad639a61cd332dbd8c56463d1e3bed5297af
verdict: approve
---

# PR Review: feat(data-centers): count Open Publica public comments with the YouTube ones on the story and map

## Summary

Automated review (#648) for PR #2981 on `feat/2980-openpublica-dc-comment-count`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `api/routes/topic_caption_facts.py`
- `dbt_project/models/marts/_schema_data_center_openpublica_comment.yml`
- `dbt_project/models/marts/data_center_openpublica_comment.sql`
- `dbt_project/tests/assert_data_center_openpublica_comment_counted_once.sql`
- `pull_requests/pr-2981-review.md`
- `tests/test_api_data_center_meeting_mentions.py`
- `tests/test_api_topic_caption_facts.py`
- `web_app/src/api/dataCenters.ts`
- `web_app/src/api/topics.ts`
- `web_app/src/components/stance/countyMapWords.ts`
- `web_app/src/utils/dataStory.test.ts`
- `web_app/src/utils/dataStory.ts`
- `web_app/src/utils/stanceEvidence.ts`
- `web_app/src/utils/stanceHeadline.test.ts`
- `web_docs/docs/development/data-center-who-spoke-up.md`

## CI Status

See the PR checks on `433cad639a61`.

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
