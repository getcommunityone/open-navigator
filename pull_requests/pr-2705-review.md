---
pr: 2705
branch: fix/2701-honest-wikidata-user-agent
title: "fix(ingestion): the Wikidata clients identify as open-navigator, never a browser"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: ab231a4fae54255250abaab955819128f6ab8901
verdict: approve
---

# PR Review: fix(ingestion): the Wikidata clients identify as open-navigator, never a browser

## Summary

Automated review (#648) for PR #2705 on `fix/2701-honest-wikidata-user-agent`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.env.example`
- `packages/core-lib/src/core_lib/http/__init__.py`
- `packages/core-lib/src/core_lib/http/user_agent.py`
- `packages/core-lib/tests/test_user_agent.py`
- `packages/ingestion/src/ingestion/wikidata/download.py`
- `packages/scrapers/src/scrapers/wikidata/wikidata_integration.py`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `ab231a4fae54`.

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
