---
pr: 4719
branch: feat/4241-gold-speaker-still
title: "feat(dbt): add gold.openpublica_speaker_still mart (#4241)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: bba6d50d3e08a779ad87ae09055fcfa475e5305d
verdict: approve
---

# PR Review: feat(dbt): add gold.openpublica_speaker_still mart (#4241)

## Summary

Automated review (#648) for PR #4719 on `feat/4241-gold-speaker-still`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_openpublica_speaker_still.yml`
- `dbt_project/models/marts/openpublica_speaker_still.sql`
- `dbt_project/models/staging/_staging.yml`
- `web_docs/docs/data-sources/openpublica.md`

## CI Status

See the PR checks on `bba6d50d3e08`.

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
