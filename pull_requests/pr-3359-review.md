---
pr: 3359
branch: fix/394-suiteone-portal-moved
title: "fix(scrapers): a retired SuiteOne portal stops the scrape and doctext with a plain error (#394)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: da993bc36522d5e5cbd54f765f553493ae5e31b8
verdict: approve
---

# PR Review: fix(scrapers): a retired SuiteOne portal stops the scrape and doctext with a plain error (#394)

## Summary

Automated review (#648) for PR #3359 on `fix/394-suiteone-portal-moved`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/suiteone/doctext.py`
- `packages/scrapers/src/scrapers/suiteone/portal.py`
- `packages/scrapers/src/scrapers/suiteone/scrape.py`
- `packages/scrapers/tests/test_suiteone_portal_moved.py`
- `web_docs/docs/guides/crawling-meetings-nationwide.md`

## CI Status

See the PR checks on `da993bc36522`.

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
