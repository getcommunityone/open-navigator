---
pr: 4032
branch: fix/4023-shapes-until-street
title: "fix(web_app): health center and camera maps show shaded shapes until street level"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: frontend-specialist subagent (read-only) and Claude Code (the session that wrote the change)
head_sha: 2ff0c3102
verdict: approve-with-nits
---

# PR Review: health center and camera maps show shaded shapes until street level

## Summary
Closes #4023. The two clustered locations maps draw state and county shapes until zoom 12, then the road map, as the
other locations tabs already do. It works on the views checked. Two edge cases the reviewer found are fixed.

## Findings
- 🔴 None.
- 🟡 Fixed: a place the atlas doesn't draw (Guam and other territories) would have opened on a blank map. It now gets the
  road map.
- 🟡 Fixed: on a tiny state the cameras' county circles could have stayed on into the road map. Their zoom is capped below
  street level.
- 🔵 While the shapes load, the key already names the county or state colour over a white map.
- 🔵 The shapes' own source (us-atlas, from Census boundaries) isn't named in the credit line.
- 🔵 The switch from shapes to road map was checked in a browser, not by an automated test.

## Scans
- Secrets, personal data, fabricated data, destructive changes: none.

## Tests
- `vitest run src/components/stance`: 561 passed on the first commit; `areaBasemap.test.tsx` rerun after the fixes.
- `tsc --noEmit`: clean on the first commit. CI's Frontend Build covers the second.
- Browser, local API: Alabama and national on both tabs, North Dakota cameras, Rhode Island and Alaska health centers.
  One click on a camera county still reaches the street.
