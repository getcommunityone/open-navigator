---
pr: 6087
branch: fix/6083-direct-first-timeout
title: "fix(scrapers): stop waiting for the home line after it fails once in a run (#6083)"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: 8954bae751a957dded6996c20b67771ff1162327
verdict: approve
---

# PR Review: fix(scrapers): stop waiting for the home line after it fails once in a run (#6083)

## Summary

Automated review (#648) for PR #6087 on `fix/6083-direct-first-timeout`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/scrape_http.py`
- `packages/scrapers/tests/test_scrape_http_direct_interface.py`

## CI Status

See the PR checks on `8954bae751a9`.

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
