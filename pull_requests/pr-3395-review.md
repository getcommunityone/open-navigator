---
pr: 3395
branch: fix/3394-polite-403-home-line
title: "fix(scrapers): PoliteClient gives a 403 over the VPN its one home-line retry (#3394)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 7cdaeb2cd43775fbbcbe2d9ee6af80b9ad85113d
verdict: approve
---

# PR Review: fix(scrapers): PoliteClient gives a 403 over the VPN its one home-line retry (#3394)

## Summary

Automated review (#648) for PR #3395 on `fix/3394-polite-403-home-line`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/platforms/http.py`
- `packages/scrapers/tests/test_polite_home_line_3394.py`
- `web_docs/docs/development/venue-event-calendars.md`

## CI Status

See the PR checks on `7cdaeb2cd437`.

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
