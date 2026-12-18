---
pr: 4611
branch: fix/4609-drive-confidential-at-root
title: "fix(drive): keep the confidential Drive folders at the top of My Drive"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 88522b656d8e9b6cea15a30a464f0e711320ae3a
verdict: approve
---

# PR Review: fix(drive): keep the confidential Drive folders at the top of My Drive

## Summary

Automated review (#648) for PR #4611 on `fix/4609-drive-confidential-at-root`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.gitignore`
- `AGENTS.md`
- `Makefile`
- `packages/core-lib/tests/test_drive_paths_under_communityone_622.py`
- `packages/hosting/src/hosting/backup/runtime_tables.py`
- `web_docs/docs/deployment/backups.md`
- `web_docs/docs/development/data-requests.md`
- `web_docs/docs/development/release-history.md`
- `web_docs/docs/quickstart.md`

## CI Status

See the PR checks on `88522b656d8e`.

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
