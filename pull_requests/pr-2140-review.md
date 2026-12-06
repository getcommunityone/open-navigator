---
pr: 2140
branch: chore/2138-python-floor-3-11-5
title: "chore(deps): raise Python floor to 3.11.5 to clear soupsieve alerts"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: d93ccba8bf8c6ff43e89be2126893722c2912c27
verdict: approve
---

# PR Review: chore(deps): raise Python floor to 3.11.5 to clear soupsieve alerts

## Summary

Automated review (#648) for PR #2140 on `chore/2138-python-floor-3-11-5`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/accessibility/pyproject.toml`
- `packages/agents/pyproject.toml`
- `packages/core-lib/pyproject.toml`
- `packages/core/pyproject.toml`
- `packages/datamodels/pyproject.toml`
- `packages/erd/pyproject.toml`
- `packages/hosting/pyproject.toml`
- `packages/ingestion/pyproject.toml`
- `packages/llm/pyproject.toml`
- `packages/scrapers/pyproject.toml`
- `uv.lock`
- `web_docs/docs/development/developing-on-windows.md`

## CI Status

See the PR checks on `d93ccba8bf8c`.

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
