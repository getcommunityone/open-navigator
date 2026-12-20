---
pr: 4834
branch: fix/4822-expired-cert-pw-stall
title: "fix(discover): skip browser fallback on TLS errors and cap Playwright timeout"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: fcc6d3d33a9a17ddff0bfd44de2b147551bd5ae1
verdict: approve
---

# PR Review: fix(discover): skip browser fallback on TLS errors and cap Playwright timeout

## Summary

Automated review (#648) for PR #4834 on `fix/4822-expired-cert-pw-stall`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/meetings_playwright_fetch.py`
- `packages/scrapers/src/scrapers/youtube/youtube_channel_discovery.py`
- `packages/scrapers/tests/test_expired_cert_pw_stall_4822.py`

## CI Status

See the PR checks on `fcc6d3d33a9a`.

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
