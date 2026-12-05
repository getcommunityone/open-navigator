---
pr: 2003
branch: fix/1598-bill-link-cited-year
title: "fix(bills): cited year next to a bill reference picks that session in meeting_bill_link"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: e376d93a722f0979194700b37a0363e66b6b20d3
verdict: approve
---

# PR Review: fix(bills): cited year next to a bill reference picks that session in meeting_bill_link

## Summary

Automated review (#648) for PR #2003 on `fix/1598-bill-link-cited-year`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_bill_link.odcs.yaml`
- `dbt_project/models/marts/_schema_meeting_bill_link.yml`
- `dbt_project/models/marts/meeting_bill_link.sql`
- `web_docs/docs/development/meeting-bill-links.md`

## CI Status

See the PR checks on `e376d93a722f`.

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
