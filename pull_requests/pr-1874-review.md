---
pr: 1874
branch: fix/1873-basis-short
title: "fix(stories): the counts under a title are one sentence; the rest is behind \"How we counted\""
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review

Closes #1873. Under a story title only the first sentence of the counts shows; the rest sits behind a panel.

## Checks

- Tests: 1,455 pass.
- `npx tsc --noEmit`: clean.

## Scans

All four clean. The same text is shown, rearranged.

## Findings

Nit: the topic story page (`TopicStory`) passes its counts as the screen's context line and is not changed.

## Verdict

approve-with-nits.
