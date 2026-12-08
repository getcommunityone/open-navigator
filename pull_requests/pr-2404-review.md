---
pr: 2404
branch: feat/2284-openpublica-transcripts-maps
title: "feat(openpublica): feed Open Publica transcripts into event_documents and the keyword maps"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: a984545e370c3884315c30a3522a54f1cb698f2d
verdict: approve
---

# PR Review: feat(openpublica): feed Open Publica transcripts into event_documents and the keyword maps

## Summary

Automated review (#648) for PR #2404 on `feat/2284-openpublica-transcripts-maps`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/event_documents.odcs.yaml`
- `dbt_project/models/marts/_schema_event.yml`
- `dbt_project/models/marts/event_documents.sql`
- `dbt_project/models/staging/_schema_stg_openpublica.yml`
- `dbt_project/models/staging/stg_openpublica__transcript.sql`
- `web_docs/docs/development/openpublica-vs-our-analysis.md`

## CI Status

See the PR checks on `a984545e370c`.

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
