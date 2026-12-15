---
pr: 3598
branch: fix/3597-release-freeze-rc-patch
title: "fix(release): freeze and pre-launch rc fixes get commands; footer rc links stop 404ing"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: f35cb3068ea485aee430858215bf2074b712305a
verdict: approve
---

# PR Review: fix(release): freeze and pre-launch rc fixes get commands; footer rc links stop 404ing

## Summary

Automated review (#648) for PR #3598 on `fix/3597-release-freeze-rc-patch`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `Dockerfile.app`
- `packages/hosting/src/hosting/release.py`
- `packages/hosting/tests/test_release_3594.py`
- `packages/hosting/tests/test_release_freeze_3597.py`
- `web_app/src/components/SiteFooter.tsx`
- `web_app/src/components/releaseVersion.test.ts`
- `web_app/src/components/releaseVersion.ts`
- `web_docs/docs/development/release-process.md`

## CI Status

See the PR checks on `f35cb3068ea4`.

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
