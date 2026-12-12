---
pr: 3298
branch: refactor/2403-share-place-match
title: "refactor(api): match topic places and data center speakers to the same government"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: c23861b079543dac9aa8fd89d25486990c80d692
verdict: approve
---

# PR Review: refactor(api): match topic places and data center speakers to the same government

## Summary

Automated review (#648) for PR #3298 on `refactor/2403-share-place-match`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `api/routes/jurisdiction_match.py`
- `api/routes/topics.py`
- `tests/test_api_data_center_positions.py`
- `tests/test_api_topic_places.py`
- `tests/test_api_topic_readings.py`
- `web_docs/docs/development/jurisdiction-name-matching.md`

## CI Status

See the PR checks on `c23861b07954`.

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

## Coordinator review

- Taken over by the overnight loop (branch idle over 2 hours). I read the code diff: `jurisdiction_match_ctes` is the same name match both routes used (strip "City of" / trailing "city", exact name first, county for county names, then city > town > …, then population). It now lives in one place, so topic places and data-center positions give the same government IDs (#2403).
- The `topic_place_meeting` tie-break is optional: `fetch_matched_places` retries by name alone only when that table is missing, and re-raises any other error. The SQL takes only bind placeholders and the fixed topic ID, never user input.
- Tests are added for both routes; all required CI checks passed before main was merged in.
- verdict: approve
