---
pr: 4200
branch: docs/4198-arithmetic-first
title: "docs(agents): work out whether a big job can finish before starting it"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude-code
head_sha: fae1ab6cefc1e7e05ff8925d947e4b91d6e91261
verdict: approve
---

# PR Review: docs(agents): work out whether a big job can finish before starting it

## Summary

Adds one section to AGENTS.md, recording the owner's own request of 2026-12-16: work out the total, the speed, the
days and the cost before starting a job over more than a few hundred records, and don't start one that can't finish.
Documentation only; no code or data changes.

## Scope of Change

- `AGENTS.md`

## CI Status

See the PR checks on `fae1ab6cefc1`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: none

## Strengths

- The rule gives a number to act on (3 days) and says what to do instead.
- The event behind it and its figures are recorded, so a later reader knows why it exists.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

None.

## Verdict

**approve**
