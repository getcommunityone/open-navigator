---
pr: 5980
branch: fix/5979-int-reason-speaker-cols
title: "fix(dbt): keep speaker_group internal in int_topic_place_reason_speaker view (#5979)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: eb4bffc6d6e7a0b9d094011aed707620e4267bc1
verdict: approve
---

# PR Review: fix(dbt): keep speaker_group internal in int_topic_place_reason_speaker view (#5979)

## Summary

Automated review (#648) for PR #5980 on `fix/5979-int-reason-speaker-cols`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_topic_place_reason.yml`
- `dbt_project/models/intermediate/int_topic_place_reason_speaker.sql`

## CI Status

See the PR checks on `eb4bffc6d6e7`.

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
