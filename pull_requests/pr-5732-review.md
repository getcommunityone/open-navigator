---
pr: 5732
branch: fix/5709-open-publica-date
title: "fix(dbt): the date in a recording's own title beats Open Publica's, and beats the day a video was posted (#5709)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: e4ffac11a845886384996027d72ffa62c51d714e
verdict: approve
---

# PR Review: fix(dbt): the date in a recording's own title beats Open Publica's, and beats the day a video was posted (#5709)

## Summary

Automated review (#648) for PR #5732 on `fix/5709-open-publica-date`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meeting_browse.py`
- `api/routes/meetings.py`
- `api/routes/openpublica_meetings.py`
- `dbt_project/contracts/meeting_openpublica.odcs.yaml`
- `dbt_project/contracts/meeting_source_map.odcs.yaml`
- `dbt_project/models/intermediate/meeting_date/_schema_int_meeting_spoken_date.yml`
- `dbt_project/models/intermediate/meeting_date/int_openpublica_meeting__title_date.sql`
- `dbt_project/models/marts/_schema_meeting_openpublica.yml`
- `dbt_project/models/marts/_schema_meeting_source_map.yml`
- `dbt_project/models/marts/meeting_openpublica.sql`
- `dbt_project/models/marts/meeting_source_map.sql`
- `packages/hosting/src/hosting/openpublica_nightly_build.py`
- `packages/hosting/tests/test_openpublica_nightly_build_4231.py`
- `tests/db/test_openpublica_dates_5709.py`
- `tests/test_api_openpublica_meetings.py`
- `web_docs/docs/data-sources/openpublica.md`
- `web_docs/docs/development/nightly-build-inventory.md`
- `web_docs/docs/development/trend-measures.md`

## CI Status

See the PR checks on `e4ffac11a845`.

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
