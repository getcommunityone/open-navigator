---
pr: 4747
branch: fix/4744-redact-api-speaker-slugs
title: "fix(api): redact raw private resident speaker slugs in lenses and search (#4744)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 492925dafebfb3b89bd426dca14861f50556d9e2
verdict: approve
---

# PR Review: fix(api): redact raw private resident speaker slugs in lenses and search (#4744)

## Summary

Automated review (#648) for PR #4747 on `fix/4744-redact-api-speaker-slugs`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/decision_people.py`
- `api/routes/lenses.py`
- `api/routes/search_postgres.py`
- `tests/test_redact_speaker_slugs_4744.py`

## CI Status

See the PR checks on `492925dafebf`.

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
