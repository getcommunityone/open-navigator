---
pr: 3317
branch: fix/3316-next-only-upcoming
title: "fix(home): What happens next lists only upcoming items (#3316)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: b3a969b4b1b931327e563d2c7a77252bb564c976
verdict: approve
---

# PR Review: fix(home): What happens next lists only upcoming items (#3316)

## Summary

Automated review (#648) for PR #3317 on `fix/3316-next-only-upcoming`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `AGENTS.md`
- `web_app/src/components/home/HomeOutcomesScroller.test.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.tsx`
- `web_app/src/utils/homeOutcomes.test.ts`
- `web_app/src/utils/homeOutcomes.ts`
- `web_docs/docs/development/site-look-and-navigation.md`

## CI Status

See the PR checks on `b3a969b4b1b9`.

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

## Coordinator review

- Checked on a local preview (Alabama · data centers, 1440×900): the numbers card keeps every KPI row (AGENTS.md #2630), split into "So far" (Votes, State bills passed · failed, Past ballot measures, News, Data center sites) and "What happens next" (Coming up, State bills pending, Ballot measures ahead). That is the owner's ask in #3316.
- Found and fixed during the check: the outcomes API leaves out bill statuses that have zero bills (Alabama serves `{passed_chamber: 1}`), so passed · failed showed "—" in place of the real "0 · 0". Now a status missing from served counts is 0, and "—" appears only when no counts are served. Tests cover both cases.
- The AGENTS.md change is one dated line recording the owner's own ask. No new data, no made-up numbers: every figure comes from `/api/topics/{topic}/outcomes`.
- verdict: approve
