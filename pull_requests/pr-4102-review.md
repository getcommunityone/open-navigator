---
pr: 4102
branch: feat/4101-ga-key-events-sync
title: "feat(hosting): add the site's key events to Google Analytics automatically"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: a043fe833c74a9683348d004580be7a9e25bd0a4
verdict: approve
---

# PR Review: feat(hosting): add the site's key events to Google Analytics automatically

## Summary

Automated review (#648) for PR #4102 on `feat/4101-ga-key-events-sync`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.env.example`
- `packages/hosting/scripts/huggingface/deploy-huggingface.sh`
- `packages/hosting/src/hosting/analytics/__init__.py`
- `packages/hosting/src/hosting/analytics/key_events.py`
- `packages/hosting/tests/test_ga_key_events_4101.py`
- `web_docs/docs/development/analytics-events.md`

## CI Status

See the PR checks on `a043fe833c74`.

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
