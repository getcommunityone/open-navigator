---
pr: 5905
branch: fix/5904-officials-script-sites
title: "fix(scrapers): read council pages on websites built by scripts (#5904)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: ddd69a5ad45f972e5914b815ca578232ebd2f9d2
verdict: approve
---

# PR Review: fix(scrapers): read council pages on websites built by scripts (#5904)

## Summary

Automated review (#648) for PR #5905 on `fix/5904-officials-script-sites`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/officials/crawl.py`
- `packages/scrapers/src/scrapers/officials/roster.py`
- `packages/scrapers/src/scrapers/platforms/http.py`
- `packages/scrapers/tests/test_officials_script_sites_5904.py`
- `web_docs/docs/development/official-directory-pages.md`

## CI Status

See the PR checks on `ddd69a5ad45f`.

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
