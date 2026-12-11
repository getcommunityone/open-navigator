---
pr: 3270
branch: fix/3216-story-states-share
title: "fix(maps): story pages' national square map shades by the share of recorded meetings (#3216)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 200396c3964f40669428f90dbe7a9f4684f3c279
verdict: approve
---

# PR Review: fix(maps): story pages' national square map shades by the share of recorded meetings (#3216)

## Summary

Automated review (#648) for PR #3270 on `fix/3216-story-states-share`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/StoryStatesMap.share.test.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_docs/docs/development/map-colour-rule.md`

## CI Status

See the PR checks on `200396c3964f`.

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

- Rule: outside reads mode, a state without sides now shades by the share of its recorded meetings, with the #3214 floor (20 recorded, 3 topic), not by raw count. When a position reading owns the grey, that grey is unchanged. The count ramp survives only when no state has a denominator, which matches #3214.
- Key: `shareKey` replaces "darker = more meetings" whenever a share is drawn. The "Too few meetings to compare" row shows only when a plain state is actually drawn.
- Hover: `shareFor` now follows `shareDraw`, so the hover line and the fill agree.
- #3221's hover card is untouched.
- I fixed one nit myself: the new `stateShareLine` had been put between `noSidesFill` and its doc comment.
- Gap, not blocking: no browser check of this ramp, because the story pages I opened start on the sides view or the overview. 333/333 vitest tests pass.

Verdict: approve-with-nits.
