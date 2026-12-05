---
pr: 1849
branch: fix/1826-caret-nowrap
title: "fix(home): the topic's caret stays on the line of its last word"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Opus 5.5)
verdict: approve
---

# PR Review: fix(home): the topic's caret stays on the line of its last word

Refs #1826. The topic's last word and the caret no longer wrap apart, so the caret can't sit alone on its own line.

## Checks

- Tests: 43 pass.
- `npx tsc --noEmit`: clean.
- Checked in Chromium on the Alabama Homelessness and shelters title: it now takes three lines, with the caret on the line of "shelters".

## Scans

All four clean. Layout only.

## Findings

None.

## Verdict

approve.
