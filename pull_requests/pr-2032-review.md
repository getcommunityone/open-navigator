---
pr: 2032
branch: fix/2013-swagit-meeting-date
title: "fix(scrapers): parse Swagit meeting dates from enclosing listing rows"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: f480438089e887d3624887a2ac578fde7b63826d
verdict: approve
---

# PR Review: fix(scrapers): parse Swagit meeting dates from enclosing listing rows

## Summary

Automated review (#648) for PR #2032 on `fix/2013-swagit-meeting-date`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/platforms/public_portals.py`
- `packages/scrapers/tests/test_platforms.py`
- `web_docs/docs/development/meeting-documents.md`

## CI Status

See the PR checks on `f480438089e8`.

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
