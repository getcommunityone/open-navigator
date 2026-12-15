---
pr: 3601
branch: fix/3600-release-cherry-pick-aware
title: "fix(release): notes and patch see cherry-picks; release-process page fixes"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 801a932e1cdae1d4eeca38f87c1847d3aefe5f83
verdict: approve
---

# PR Review: fix(release): notes and patch see cherry-picks; release-process page fixes

## Summary

Automated review (#648) for PR #3601 on `fix/3600-release-cherry-pick-aware`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/src/hosting/release.py`
- `packages/hosting/tests/test_release_freeze_3597.py`
- `web_docs/docs/development/release-process.md`

## CI Status

See the PR checks on `801a932e1cda`.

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
