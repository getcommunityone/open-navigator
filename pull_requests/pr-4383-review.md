---
pr: 4383
branch: feat/4382-docs-on-demand
title: "feat(hosting): keep the local docs site off until someone presses Start docs"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 3d60c52e2645e137af2520ab87fd98f5e4027697
verdict: approve
---

# PR Review: feat(hosting): keep the local docs site off until someone presses Start docs

## Summary

Automated review (#648) for PR #4383 on `feat/4382-docs-on-demand`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `AGENTS.md`
- `CLAUDE.md`
- `README.md`
- `packages/hosting/src/hosting/docs_launcher.py`
- `packages/hosting/tests/test_docs_launcher_4382.py`
- `start-all.ps1`
- `start-all.sh`
- `stop-all.sh`
- `tests/test_start_all_787.py`
- `web_docs/docs/development/port-guide.md`
- `web_docs/docs/development/start-all.md`
- `web_docs/docs/development/volunteer-start-here.md`
- `web_docs/docs/for-developers.md`
- `web_docs/docs/quickstart.md`

## CI Status

See the PR checks on `3d60c52e2645`.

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
