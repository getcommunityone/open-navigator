---
pr: 3143
branch: fix/3079-drop-sided-kpi
title: "fix(home): drop the public-side number from the drilled map's KPI strip (#3079)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 6d8d6e08b68ef36bbaf0940e45c25d14df3706c1
verdict: approve
---

# PR Review: fix(home): drop the public-side number from the drilled map's KPI strip (#3079)

## Summary

Automated review (#648) for PR #3143 on `fix/3079-drop-sided-kpi`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/MapMeetingKpis.test.tsx`
- `web_app/src/components/home/MapMeetingKpis.tsx`
- `web_app/src/components/home/round37.test.tsx`
- `web_app/src/components/home/shapeMeasure.test.ts`
- `web_app/src/components/home/shapeMeasure.ts`
- `web_docs/docs/development/site-look-and-navigation.md`

## CI Status

See the PR checks on `6d8d6e08b68e`.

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
