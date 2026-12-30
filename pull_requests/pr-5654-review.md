---
pr: 5654
branch: fix/5618-remove-bot-check-scraper
title: "fix(scrapers): remove the eBoard scraper made to pass a bot check"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: c28f448e9e17d9b875e03426422e627b8182f64c
verdict: approve
---

# PR Review: fix(scrapers): remove the eBoard scraper made to pass a bot check

## Summary

Automated review (#648) for PR #5654 on `fix/5618-remove-bot-check-scraper`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/agents/agents/advocacy.py`
- `packages/agents/agents/parser.py`
- `packages/agents/agents/scraper_undetected.py`
- `packages/agents/tests/test_no_bot_check_scraper_5618.py`
- `web_docs/docs/integrations/eboard-automated.md`

## CI Status

See the PR checks on `c28f448e9e17`.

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
