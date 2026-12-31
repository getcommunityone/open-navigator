---
pr: 5797
branch: feat/5791-maps-own-town
title: "feat(web_app): Maps shows your town's latest decisions beside the map (#5791)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: add63400f4986e5bdf32ffec99656f724b907aa4
verdict: approve
---

# PR Review: feat(web_app): Maps shows your town's latest decisions beside the map (#5791)

## Summary

Automated review (#648) for PR #5797 on `feat/5791-maps-own-town`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/5797/maps-own-town.png`
- `web_app/src/api/townMeetings.ts`
- `web_app/src/components/explorer/ExplorerMapLayout.tsx`
- `web_app/src/components/explorer/MeetingTopicView.test.tsx`
- `web_app/src/components/explorer/MeetingTopicView.tsx`
- `web_app/src/components/explorer/OwnTownCard.test.tsx`
- `web_app/src/components/explorer/OwnTownCard.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_docs/docs/guides/data-explorer-matrix-map.md`

## CI Status

See the PR checks on `add63400f498`.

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
