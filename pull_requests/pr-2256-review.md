---
pr: 2256
branch: fix/2253-dc-map-state-bubbles
title: "fix(stories): national data center map draws per-state count bubbles, no box grid"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: c8b8d83a83ce12bca22cb91a3cd7e2125faed312
verdict: approve
---

# PR Review: fix(stories): national data center map draws per-state count bubbles, no box grid

## Summary

Automated review (#648) for PR #2256 on `fix/2253-dc-map-state-bubbles`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/SiteMarks.tsx`
- `web_app/src/components/stance/siteMarkers.test.ts`
- `web_app/src/components/stance/siteMarkers.ts`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `c8b8d83a83ce`.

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
