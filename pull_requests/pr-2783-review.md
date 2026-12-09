---
pr: 2783
branch: fix/2761-move-no-government-videos
title: "fix(dbt): move videos on places with no government to the town or county that governs them"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: coordinator (Claude Code), against .claude/review-rubric.md
head_sha: see branch head
verdict: approve-with-nits
---

# PR Review: move videos on places with no government to the town or county that governs them

## Summary

Closes #2761. 1,971 reviewed override rows re-file videos from places with no government to their governing or
correct government. The owner approved the proposal posted on #2761, minus the uncertain rows, which are held.
Applied locally with the existing #514 repair; a second dry run reports 0.

## Scans
- **Secrets, personal data:** none. Evidence columns hold public video titles of government meetings.
- **Fabricated data:** none. Every move cites the channel description or the title.
- **Destructive data changes:** reassignments only (no deletes). The 769 videos with no provable town keep their rows,
  served with no place, as the seed already does for citizen-media channels. `int_events_channels` drops 3
  wrong-jurisdiction rows, the repair's standard step.

## Checks
- Seed and `int_youtube__attribution_override` build and tests pass; repair write counts in the PR body; re-run dry
  run 0.

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None.

### 🔵 Nits (left, with reasons)
1. **769 videos lose their place.** Most have no title in bronze, and the rest name two towns or none
   (Dover-Sherborn regional schools and sports). Showing them under one town would be a claim we can't prove
   (AGENTS.md). A later title fetch could place some.
2. **Seed size.** The seed grows from 2,797 to 4,768 rows. That's fine for `dbt seed`, and per-video rows are the
   pattern #777 set.
3. **Aggregating table marts** refresh on their next scheduled build, not in this PR.
