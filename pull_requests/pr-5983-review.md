---
pr: 5983
branch: feat/5982-vote-vs-discussion-reasons
title: "feat(reasons): split topic question reasons into votes (decisions) and general discussion (#5982)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 628fe6d60f04184d93a12708711f95b7fea23269
verdict: approve
---

# PR Review: feat(reasons): split topic question reasons into votes (decisions) and general discussion (#5982)

## Summary

Automated review (#648) for PR #5983 on `feat/5982-vote-vs-discussion-reasons`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_place_reason.odcs.yaml`
- `dbt_project/contracts/topic_place_reason_person.odcs.yaml`
- `dbt_project/models/intermediate/_schema_int_topic_place_reason.yml`
- `dbt_project/models/intermediate/int_topic_place_reason_speaker.sql`
- `dbt_project/models/marts/_schema_side_reasons.yml`
- `dbt_project/models/marts/topic_place_reason.sql`
- `dbt_project/models/marts/topic_place_reason_person.sql`
- `tests/test_api_topic_question_readings.py`
- `web_app/src/components/home/SideReasons.tsx`
- `web_app/src/components/home/sideReasons.test.tsx`
- `web_app/src/components/home/sideReasons.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/side-reasons.md`

## CI Status

See the PR checks on `628fe6d60f04`.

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
