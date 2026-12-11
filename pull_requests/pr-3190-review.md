---
pr: 3190
branch: fix/3188-story-screens-draw-boxes
title: "fix(stories): over-time and concerns draw boxes again; next-steps is exempt by rule (#3188)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: bf9ebc90abfe56e828417941cca349d7bb78b0a9
verdict: approve
---

# PR Review: fix(stories): over-time and concerns draw boxes again; next-steps is exempt by rule (#3188)

## Summary

Automated review (#648) for PR #3190 on `fix/3188-story-screens-draw-boxes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/box-coverage.check.mjs`
- `web_app/src/components/stance/FitDisplay.test.tsx`
- `web_app/src/components/stance/FitDisplay.tsx`
- `web_app/src/components/stance/SitesTimelinePanel.tsx`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `bf9ebc90abfe`.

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

## Coordinator review (overnight loop, 2026-12-11 04:5x CST)

Read the diff. Each new `data-box` sits on a mark that is one real record: a site dot is one site in the tracker data, and a `CountBars` bar is one non-zero count (zero rows are filtered out before render). So no placeholder box is added to pass the check. The next-steps exemption is an explicit, commented set in the check, and the docs say why. Evidence: box-coverage GA and AL at 412 and 360 wide, 0 failures; vitest stance+utils 1781/1781; tsc clean. Nit: over-time now offers about 2,300 landing marks on a national scope; the particle flight picks among them, which costs only one querySelectorAll per flight.

Coordinator verdict: approve.
