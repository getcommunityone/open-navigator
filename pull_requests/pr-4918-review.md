---
pr: 4918
branch: fix/4917-ntfy-drive-screenshots
title: "fix(ops): store ntfy screenshots in private Google Drive instead of public ntfy"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: 8b8b59c441a10e1fb4fd27deb401ffd802c8a051
verdict: approve
---

# PR Review: fix(ops): store ntfy screenshots in private Google Drive instead of public ntfy

## Summary

Automated review (#648) for PR #4918 on `fix/4917-ntfy-drive-screenshots`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/notify/daily_brief.py`
- `packages/core-lib/src/core_lib/notify/ntfy.py`
- `packages/core-lib/src/core_lib/notify/screenshot.py`
- `packages/core-lib/tests/test_ntfy_4904.py`
- `packages/hosting/src/hosting/city_batch_load.py`
- `packages/hosting/tests/test_city_batch_load_4904.py`
- `web_docs/docs/development/job-alerts.md`

## CI Status

See the PR checks on `8b8b59c441a1`.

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
