---
pr: 4747
branch: fix/4744-redact-api-speaker-slugs
title: "fix(api): redact raw private resident speaker slugs in lenses and search (#4744)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 7000f0ef26500bdef704ab0b9639b8401f3a4e76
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
- `pull_requests/pr-4747-review.md`
- `tests/test_redact_speaker_slugs_4744.py`

## CI Status

See the PR checks on `7000f0ef2650`.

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
