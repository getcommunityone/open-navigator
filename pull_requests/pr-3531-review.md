---
pr: 3531
issue: 3530
verdict: approve-with-nits
reviewer: Claude Opus 5.5 (agent self-review against .claude/review-rubric.md)
date: 2026-12-14
---

# PR #3531 review: a carried "spoke against" filter with nobody on that side no longer blanks the map

## Scans
- Secrets: none (pre-commit secret hooks passed).
- Fabricated data in a served path: none. The note states a fact computed from the served reads (no area has a person on that side); no numbers are added.
- Personal data: none added.
- Destructive data changes: none (frontend only).

## Correctness
- `spokeWithin` returns the side as asked while the reads are loading, so nothing flickers; the map isn't drawn before the data loads anyway.
- National: the hook applies it to `nationalData`. Drilled state: the hook now passes the side as asked (`askedSpoke`) in `shape`, and `HomeShapeMap` applies it to the state's own reads. A side that matches nationally but not in one state draws that state's counties unfiltered, with the note.
- The left column's sides row, the hover passages and the quote cards all read the applied `spoke`, so they agree with the map.
- Scope rule (`web_app/CLAUDE.md`): the filter is not dropped silently. The note says it isn't applied, and the parameter stays in the URL for the places where it matches.

## Tests and docs
- 4 new vitest cases; `src/components/home` and `src/hooks`: 458 passed. `tsc` clean. Checked in a browser on the branch.
- Docs: Decision (14 Dec 2026, #3530) in `site-look-and-navigation.md`.

## Nits
- At national scope, "here" in the note means the states we read; it reads naturally, but "in the states we read" would be more exact.
