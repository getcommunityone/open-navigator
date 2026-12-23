---
pr: 5179
branch: fix/5155-place-counts-follow-topic-meeting
title: "fix(topics): count a place's found meetings from the nightly topic_meeting table"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: 66bcc1cfd6e55eb5333a359573cdf17ac2e2ca32
verdict: approve
---

# PR Review: fix(topics): count a place's found meetings from the nightly topic_meeting table

## Summary

Automated review (#648) for PR #5179 on `fix/5155-place-counts-follow-topic-meeting`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `dbt_project/selectors.yml`
- `dbt_project/tests/assert_topic_place_meeting_within_topic_meeting_year.sql`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/tests/test_topic_nightly_4582.py`
- `tests/db/test_found_places_from_topic_meeting_5155.py`
- `web_docs/docs/development/nightly-rebuild-guard.md`

## CI Status

See the PR checks on `66bcc1cfd6e5`.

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
