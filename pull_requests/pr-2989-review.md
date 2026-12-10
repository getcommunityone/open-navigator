---
pr: 2989
branch: fix/2987-dc-no-item-whole-read
title: "fix(data-centers): meetings with no data center item leave the map when the whole transcript was read"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: b7e13fec082398175c6b22b23b0b1dff124fa9eb
verdict: approve
---

# PR Review: fix(data-centers): meetings with no data center item leave the map when the whole transcript was read

## Summary

Automated review (#648) for PR #2989 on `fix/2987-dc-no-item-whole-read`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/.venv_dbt`
- `dbt_project/models/marts/_schema_data_center_meeting_lean.yml`
- `dbt_project/models/marts/data_center_meeting_lean.sql`
- `dbt_project/models/staging/stg_jev__transcript_screen.sql`
- `dbt_project/tests/data_center_meeting_lean_whole_read_no_item_excluded.sql`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `b7e13fec0823`.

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
