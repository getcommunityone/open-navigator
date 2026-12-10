---
pr: 2978
branch: feat/2975-county-card-controls
title: "feat(map): county quote card stays put, steps through quotes and turns sound on"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 59008512a9496868ff1a968a1e744d12c43e4b35
verdict: approve
---

# PR Review: feat(map): county quote card stays put, steps through quotes and turns sound on

## Summary

Automated review (#648) for PR #2978 on `feat/2975-county-card-controls`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/countyPassage.test.ts`
- `web_app/src/components/home/countyPassage.ts`
- `web_app/src/components/stance/QuoteCard.css`
- `web_app/src/components/stance/QuoteCard.tsx`
- `web_app/src/lib/youtubeEmbed.test.ts`
- `web_app/src/lib/youtubeEmbed.ts`
- `web_docs/docs/development/site-look-and-navigation.md`

## CI Status

See the PR checks on `59008512a949`.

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
