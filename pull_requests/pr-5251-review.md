---
pr: 5251
branch: feat/5250-national-page-tiles
title: "feat(web): National page opens with the map, then one simple tile per topic"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: coordinator (the session that wrote the change; no second reader)
verdict: approve-with-nits
---

# PR Review: feat(web): National page opens with the map, then one simple tile per topic

## Summary
The National page now opens with the map, then one tile per topic with one count from a source the site already uses. One
small read-only endpoint is added. On hold: the owner asked that nothing in this series be merged yet.

## Scans
- Secrets: clean.
- Fabricated data: clean. A topic with no source, or a failed count, shows its description.
- Personal data: clean. The shelter count excludes private shelters with the same filter as the map (tested).
- Nonprofit and neutral: clean. The nonprofit line is on the page.
- Destructive data changes: none.

## Findings
### Blocking
None.
### Should fix
None open.
### Nits
- On some widths the "i" wraps to its own line after a long label.
- The job center count downloads about 2,000 points to count them. A per-state count like the shelters' would be lighter.
- Not seen with real counts.

## Verdict
**approve-with-nits**, held for the owner.
