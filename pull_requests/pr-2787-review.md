---
pr: 2787
branch: feat/2785-openpublica-speaker-name-map
title: "feat(dbt): keep Open Publica public speakers' full names in a private bronze map"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 1f40fc85475ead447be8208839c2475dbcdd1360
verdict: approve
---

# PR Review: feat(dbt): keep Open Publica public speakers' full names in a private bronze map

## Summary

Automated review (#648) for PR #2787 on `feat/2785-openpublica-speaker-name-map`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/bronze/_schema_bronze_openpublica_comment_speaker.yml`
- `dbt_project/models/bronze/bronze_openpublica_comment_speaker.sql`
- `dbt_project/models/intermediate/_schema_int_openpublica_summary.yml`
- `dbt_project/models/intermediate/int_openpublica_comment__speaker.sql`
- `dbt_project/models/marts/_schema_openpublica_vote_comment.yml`
- `dbt_project/models/marts/openpublica_meeting_comment.sql`
- `web_docs/docs/development/openpublica-votes-and-comments.md`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `1f40fc85475e`.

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
