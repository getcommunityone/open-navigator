---
pr: 4429
branch: fix/4403-show-official-bios
title: "fix(places): show officials' own published biographies, and flag ones that mention family"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: da587058990fb118c5d7db01899ff07afaddd619
verdict: approve
---

# PR Review: fix(places): show officials' own published biographies, and flag ones that mention family

## Summary

Automated review (#648) for PR #4429 on `fix/4403-show-official-bios`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `AGENTS.md`
- `api/routes/governing_bodies.py`
- `tests/test_api_governing_bodies.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/governing-bodies.md`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `da587058990f`.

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
