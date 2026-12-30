---
pr: 5734
branch: fix/5707-meeting-twice
title: "fix(dbt): an Open Publica meeting takes the day its government lists, so a town shows it once (#5707)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 993e6174417d2cd275ce14a118bbd96897093360
verdict: approve
---

# PR Review: fix(dbt): an Open Publica meeting takes the day its government lists, so a town shows it once (#5707)

## Summary

Automated review (#648) for PR #5734 on `fix/5707-meeting-twice`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_source_map.odcs.yaml`
- `dbt_project/contracts/place_platform_meeting.odcs.yaml`
- `dbt_project/models/intermediate/meeting_date/_schema_int_meeting_spoken_date.yml`
- `dbt_project/models/intermediate/meeting_date/int_openpublica_meeting__platform_date.sql`
- `dbt_project/models/marts/_schema_meeting_source_map.yml`
- `dbt_project/models/marts/_schema_place_platform_meeting.yml`
- `dbt_project/models/marts/meeting_source_map.sql`
- `dbt_project/models/marts/place_platform_meeting.sql`
- `packages/hosting/src/hosting/openpublica_nightly_build.py`
- `packages/hosting/tests/test_openpublica_nightly_build_4231.py`
- `pull_requests/pr-5734-review.md`
- `tests/db/test_openpublica_dates_5709.py`
- `tests/db/test_platform_meeting_key_5716.py`
- `web_docs/docs/data-sources/openpublica.md`
- `web_docs/docs/development/nightly-build-inventory.md`
- `web_docs/docs/development/whats-new-recent-meetings.md`

## CI Status

See the PR checks on `993e6174417d`.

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
