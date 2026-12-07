---
pr: 2282
branch: feat/api-rate-limits-ip-blocking
title: "feat(api): per-IP rate limits, IP blocklist and real client-IP logging"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 4c741371a08a893202c99b8628e9d48828677bb4
verdict: approve
---

# PR Review: feat(api): per-IP rate limits, IP blocklist and real client-IP logging

## Summary

Automated review (#648) for PR #2282 on `feat/api-rate-limits-ip-blocking`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.huggingface/ip-blocklist.txt`
- `.huggingface/nginx.conf`
- `.huggingface/start.sh`
- `Dockerfile.huggingface`
- `api/main.py`
- `packages/core-lib/src/core_lib/http/ratelimit.py`
- `packages/core-lib/tests/test_ratelimit.py`
- `web_docs/docs/development/rate-limits.md`

## CI Status

See the PR checks on `4c741371a08a`.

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
