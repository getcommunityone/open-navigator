---
pr: 2273
branch: feat/2271-meeting-date-confidence
title: "feat(dbt): correct Open Publica meeting dates on evidence, with a confidence, and list our own date conflicts"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 700ee42757673c043d7597109006cf80eff23f4a
verdict: approve
---

# PR Review: feat(dbt): correct Open Publica meeting dates on evidence, with a confidence, and list our own date conflicts

## Summary

Automated review (#648) for PR #2273 on `feat/2271-meeting-date-confidence`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_openpublica.odcs.yaml`
- `dbt_project/macros/spoken_meeting_date.sql`
- `dbt_project/models/intermediate/meeting_date/_schema_int_meeting_spoken_date.yml`
- `dbt_project/models/intermediate/meeting_date/int_event_meeting__spoken_date.sql`
- `dbt_project/models/intermediate/meeting_date/int_openpublica_meeting__spoken_date.sql`
- `dbt_project/models/marts/_schema_meeting_date_review.yml`
- `dbt_project/models/marts/_schema_meeting_openpublica.yml`
- `dbt_project/models/marts/meeting_date_review.sql`
- `dbt_project/models/marts/meeting_openpublica.sql`
- `web_docs/docs/data-sources/openpublica.md`

## CI Status

See the PR checks on `700ee4275767`.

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
