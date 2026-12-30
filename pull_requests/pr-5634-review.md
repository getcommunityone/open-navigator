---
pr: 5634
branch: feat/5623-officials-together
title: "feat(reels): Officials shows who spoke on the same decisions (#5623)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 07e0511e77380fc95a4970f3b6c2a7a5b264b1ab
verdict: approve-with-nits
---

# PR Review: Officials shows who spoke on the same decisions (#5623)

## Summary

The Officials tab of the Reels Topic map becomes a picture of who spoke on the same decisions in one meeting. Names not on
the town's list are shown by surname as heard, and marked so.

## Scope of Change

- **API:** `api/reel_officials.py` decides, over the whole meeting, what each person recorded with an office is called.
  `GET /api/reels/meetings/{id}`: `officials[]` gains `heard`.
- **Web:** `officialWeb.ts` (circles, lines, seating, title), `OfficialWeb.tsx` (the picture, in `ChartFrame`) and
  `OfficialsTab.tsx` (the clips beside it, the short list, the town's own list).
- **Docs:** `reels-design.md`.

## CI Status

Backend, frontend, docs and API type checks run on this pull request; merged only when green.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None in this change. Times such as 13:53:20 in one Federal Way meeting look longer than a meeting can be. The clip's own data
has them; #5591 corrects clip times.

### 🔵 Nits

- With 18 people named, two labels touch at 390 px. They can still be read.
- A badly misheard surname can stand as a second person. The dashed ring and the words under it say so.

## Neutrality and privacy

- **Officials only.** Someone recorded without an office is never returned, listed or drawn. A chair or supervisor is named only
  when the record says which public body, because private groups have those titles too.
- **Surname only** for a name as heard; no first name, except an initial when two people share a surname.
- **No votes, sides or scores.** A line means two people spoke on the same decision, and the page says it isn't a vote and
  doesn't mean they agreed. Everyone is drawn by the same rule, sized by decisions spoken on.
- The town's current list is labelled as today's, with "They may not have been at this meeting."

## Verification

- Read `reel_officials.py`, the route's change, `officialWeb.ts` and `OfficialsTab.tsx` in full.
- Python: 96 passed in the three related files. Web: 234 passed in the related files. `tsc` and `ruff` clean.
- Looked at 12 views at 1440x1000 and 390x844: nine, two, one and no named officials, a person pressed and a pair pressed.
