---
pr: 3609
branch: fix/3573-vpn-guard-cli-json
title: "fix(scrapers): keep vpn_guard status JSON on one stdout line"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 4ccf3bff23f477fcf43557816eec77c898306187
verdict: approve
---

# PR Review: fix(scrapers): keep vpn_guard status JSON on one stdout line

## Summary

Automated review (#648) for PR #3609 on `fix/3573-vpn-guard-cli-json`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/vpn_guard.py`
- `packages/scrapers/tests/test_youtube_vpn_guard.py`

## CI Status

See the PR checks on `4ccf3bff23f4`.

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
