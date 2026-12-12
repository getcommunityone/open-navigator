---
pr: 3386
branch: fix/3001-youtube-place-overrides
title: "fix(youtube): city channels and two shared channels move to the government Open Publica and their titles name (#3001)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: coordinator (open-navigator-ba), against .claude/review-rubric.md
verdict: approve-with-nits
---

# PR Review: fix(youtube): city channels and two shared channels move to the government Open Publica and their titles name (#3001)

## Summary
404 reviewed seed rows (16 channel-wide defaults, per-video rows on two shared channels, and 14 rows for videos with no
channel id) bring our YouTube place into line with Open Publica on every shared video: 1,032 of 1,032, from 763. They
were applied locally with the documented repair, dry run first, and the move list was checked channel by channel.

## Rubric checks
- **Issue and branch**: `fix/3001-…`, `Closes #3001`; the issue has its four parts.
- **Evidence**: every row carries its reason (the title, Open Publica's place, or the channel's content). The defaults
  went only to channels whose titles show a single city government; Greensboro's one county video has its own row.
- **No guessed place**: untitled videos on the shared Omaha / Douglas County channel, and Chittenden community
  programmes, get an empty jurisdiction rather than a pick. That is the existing convention for non-attributable
  videos (#779).
- **Destructive changes**: none in the PR. The local repair rewrote geo columns only, through the reviewed
  run-operation, and removing the rows and re-running the repair undoes it.
- **Privacy**: government channels only.
- **Tests**: seed, override model and `assert_youtube_attribution_override_applied` pass (24/24).
- **Docs**: `youtube-discovery.md` is updated in the same PR.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important)
None.

### Nits
- The six Douglas County committee titles ("Finance Committee meeting …") are matched by committee name. That matches
  the channel's reviewed #777/#779 rows, but a future Omaha City Council committee with the same name would be
  misread. The rule lives only in the session's planning script, not in code, so it can't drift.
- The repair also fills an empty `city` / `state` on about 4,800 videos already on the right government. That's
  cosmetic and consistent with the override, but it inflates the change count in the log.
