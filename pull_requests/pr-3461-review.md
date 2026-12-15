---
pr: 3461
branch: fix/3459-heard-name-own-words
title: "fix(meeting-reading): a resident who says their name at the mic is named First L., not left blank"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: github-actions
head_sha: a0df0044099c2dc1312779add1f53f65b13d6727
verdict: approve
---

# PR Review: fix(meeting-reading): a resident who says their name at the mic is named First L., not left blank

## Summary

Automated review (#648) for PR #3461 on `fix/3459-heard-name-own-words`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/staging/meetings/_schema_stg_meeting_pass2.yml`
- `dbt_project/models/staging/meetings/stg_meeting_pass2_turn.sql`
- `dbt_project/tests/assert_own_words_name_never_official.sql`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `a0df0044099c`.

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
