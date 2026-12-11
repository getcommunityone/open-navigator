---
pr: 3223
branch: fix/3221-map-controls-by-pointer
title: "fix(home): the map's video controls sit by the pointer in the drill-down hover card (#3221)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 95de5829a9809d0bf951b61440e91540171064f1
verdict: approve
---

# PR Review: fix(home): the map's video controls sit by the pointer in the drill-down hover card (#3221)

## Summary

Automated review (#648) for PR #3223 on `fix/3221-map-controls-by-pointer`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `AGENTS.md`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/MapQuoteControls.test.tsx`
- `web_app/src/components/home/MapQuoteControls.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/QuoteCard.css`
- `web_docs/docs/development/site-look-and-navigation.md`

## CI Status

See the PR checks on `95de5829a980`.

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

- Read the diff and both screenshots (`.playwright-mcp/3221-national.png`, `3221-drilled.png`). One hover card sits by the pointer; on the national map it holds the drill line, the step row and the sound button, and it stays inside the map frame in both views.
- Hook order in `useRestedPlace` is kept and the #3197 hold-release counter bump is still there; moving onto the card holds the place, so it can't switch under the mouse.
- The step label is "quotes", or "votes" under the Official votes layer, and matches what a step moves through. No numbers are made up: the counts come from the existing quote list.
- AGENTS.md: one dated line, recording the owner's own 2026-12-11 feedback (#3221). It adds no new rule.
- Nit, not blocking: the drill line's click went through tests only, not through the browser. It reuses the existing `onBox` handler.

Verdict: approve.
