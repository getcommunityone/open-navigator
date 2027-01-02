---
pr: 6094
branch: fix/6093-archive-refused-page
title: "fix(scrapers): one refused archive.org copy no longer stops the council history every night (#6093)"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: f29171563bdcb1f24699b1ac90a81a7c2daf370d
verdict: approve
---

# PR Review: fix(scrapers): one refused archive.org copy no longer stops the council history every night (#6093)

## Summary

Automated review (#648) for PR #6094 on `fix/6093-archive-refused-page`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/officials/archive_history.py`
- `packages/scrapers/tests/test_council_history_6065.py`
- `web_docs/docs/development/official-directory-pages.md`

## CI Status

See the PR checks on `f29171563bdc`.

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
