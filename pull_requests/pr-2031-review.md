---
pr: 2031
branch: fix/2021-student-passages
title: "fix(privacy): student events leave topic passages, and students' first names leave school-district passages"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 6311446d356126434c0ac450de5ae8a9b7f07182
verdict: approve
---

# PR Review: fix(privacy): student events leave topic passages, and students' first names leave school-district passages

## Summary

Automated review (#648) for PR #2031 on `fix/2021-student-passages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/privacy_redaction.py`
- `api/routes/topic_outcomes.py`
- `api/routes/topic_policy.py`
- `api/routes/topic_timeline.py`
- `api/routes/topics.py`
- `api/seo.py`
- `api/student_events.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/student_event_video.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_student_event_video.yml`
- `dbt_project/models/marts/student_event_video.sql`
- `dbt_project/tests/assert_student_event_video_covers_known_banquet.sql`
- `packages/core-lib/src/core_lib/privacy/student_passages.py`
- `tests/db/seed.sql`
- `tests/test_student_passages.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `6311446d3561`.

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
