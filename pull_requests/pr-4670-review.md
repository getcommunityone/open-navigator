---
pr: 4670
branch: fix/4658-town-lists-all-sources
title: "fix(meetings): town lists show placed 2025-on meetings from every transcript source"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: c0d711383399d34a3daaa6a718df28f994a2dc63
verdict: approve
---

# PR Review: fix(meetings): town lists show placed 2025-on meetings from every transcript source

## Summary

Automated review (#648) for PR #4670 on `fix/4658-town-lists-all-sources`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/place_transcribed_meeting.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/models/marts/_schema_place_transcribed_meeting.yml`
- `dbt_project/models/marts/place_transcribed_meeting.sql`
- `web_docs/docs/development/whats-new-recent-meetings.md`

## CI Status

See the PR checks on `c0d711383399`.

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
