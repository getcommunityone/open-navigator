---
pr: 3145
branch: fix/3108-site-pin-colours
title: "fix(map): operating data center pins blue, under construction orange, off the cluster slate (#3108)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5, /pr-review)
head_sha: d7539763e
verdict: approve-with-nits
---

# PR Review: fix(map): operating data center pins blue, under construction orange, off the cluster slate (#3108)

## Summary

The data center pins now follow the owner's colours (2026-12-10):
- Operating with a matched building: blue square, `BUILDING_INK` #2563EB. Its street-map outline is the same blue,
  with a light blue fill (`OUTLINE_FILL` #60A5FA).
- Operating without a building: navy diamond, a new `OPERATING_INK` #1E3A8A. Before, this pin used the cluster slate.
- Under construction: orange triangle, `CONSTRUCTION_INK` #EA580C.
- Planned: unchanged.

## Scope of Change

5 files, +32/-14: `siteMarkers.ts`, `siteStreet.ts`, `siteMark.test.tsx`, `siteStreet.test.ts`, and
`web_docs/docs/development/map-colour-rule.md`.

## CI Status

Required checks were running at review time; merge waits for them. Agent run: vitest `src/components/stance` and
`src/components/home` 699 of 699 passed, and `tsc --noEmit` is clean. GitHub reports the PR as mergeable with main.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none.
- Fabricated data: none (colours only).
- Personal data: none.
- Destructive data changes: none.

## Verification against the issue

- The constants match the Contract, and `OUTLINE_STROKE = BUILDING_INK` is kept.
- `SITE_STYLE` (state map) and `MARK_STYLE` (street map) both use the new constants, so the legends, which read from
  these styles, change with them (CLAUDE.md, legends from the same palette constants).
- New test: no filled pin uses `CLUSTER_FILL`. The existing test (#2845) keeps the marks distinct and off `BOX_COLORS`.
- The docs page records the change, with the date and the owner.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

1. Provenance: another session created this worktree at 22:01 on 2026-12-10 and left these edits uncommitted and
   unpushed. The overnight loop's build agent found them two hours later, checked them against the issue, ran the tests
   and committed them. The content matches the issue's Contract line by line.
2. Nobody has looked at the map by eye. A quick look at a drilled state with all three statuses (and the street map's
   building outline) after merge would confirm the orange reads as "under construction" and not as "against" next to a
   red county.

## Verdict

**approve-with-nits**
