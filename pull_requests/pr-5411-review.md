---
pr: 5411
branch: fix/5410-enrich-gt990-hardening
title: "fix(scrapers): harden gt990 enricher async I/O, XML parsing, and UTC timestamps"
author: BlueHopper6
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: 758248ef554f4093ef6073c1f39bc81d20120adb
verdict: approve
---

# PR Review: fix(scrapers): harden gt990 enricher async I/O, XML parsing, and UTC timestamps

## Summary

Automated review (#648) for PR #5411 on `fix/5410-enrich-gt990-hardening`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/irs/enrich_nonprofits_gt990.py`
- `tests/test_enrich_nonprofits_gt990.py`

## CI Status

See the PR checks on `758248ef554f`.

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
