---
pr: 3020
branch: fix/3003-public-comment-speaker-id
title: "fix(privacy): serve an opaque speaker_id in data_center_public_comment (#3003)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: c1b8c4e0b689dc0a4443b878a1031a716ead4956
verdict: approve
---

# PR Review: fix(privacy): serve an opaque speaker_id in data_center_public_comment (#3003)

## Summary

Automated review (#648) for PR #3020 on `fix/3003-public-comment-speaker-id`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/data_center_public_comment.odcs.yaml`
- `dbt_project/models/marts/_schema_data_center_meeting_position.yml`
- `dbt_project/models/marts/data_center_public_comment.sql`
- `tests/db/test_data_center_public_comment_speaker_id_3003.py`
- `web_docs/docs/development/data-center-who-spoke-up.md`

## CI Status

See the PR checks on `c1b8c4e0b689`.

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
