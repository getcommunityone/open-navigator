---
pr: 3310
branch: fix/3308-county-card-always
title: "fix(home): every county with meetings shows the pointer card, not only counties with quotes (#3308)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 762d3fcb034f1f03b253438657ed574629d2ba8f
verdict: approve
---

# PR Review: fix(home): every county with meetings shows the pointer card, not only counties with quotes (#3308)

## Summary

Automated review (#648) for PR #3310 on `fix/3308-county-card-always`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/MapQuoteControls.test.tsx`
- `web_app/src/components/home/MapQuoteControls.tsx`
- `web_app/src/components/stance/QuoteCard.css`
- `web_docs/docs/development/topic-map-public-comment.md`

## CI Status

See the PR checks on `762d3fcb034f`.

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

- Checked in a local preview of the branch, Alabama data centers. Chilton and Calhoun show the reading card. Jefferson keeps its quote card. After a close on Jefferson, Chilton shows its card.
- The reading reuses the line already shown above the map (no new wording). It appears only for a county with meetings, and nothing is made up.
- The card stays beside the pointer and covers neither the numbers card nor the video card (AGENTS.md #3197/#3221).
- 840/840 home+stance; tsc clean; doc updated.

Verdict: **approve**. No blocking findings.
