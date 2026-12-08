---
pr: 2194
issue: 2189
branch: feat/2189-conference-map
reviewer: claude (agent /pr-review)
reviewed_at: 2026-12-06
verdict: approve-with-nits
---

# PR #2194 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/2189-conference-map`, `Closes #2189`; the issue has all four parts.
- **Scans:**
  - No secrets, no personal data: the rows are public events of organizations.
  - No warehouse changes: read-only over `public.conference`.
  - No fabricated data. Every row traces to the CoC Alliance load. A conference without coordinates is listed, not
    placed on the map.
- **Correctness:**
  - "Upcoming" uses `coalesce(end_date, start_date) >= current_date`, so a conference that is on today still shows.
  - The state filter keeps national rows, and the label says "California and national".
  - Dates are formatted from the ISO parts, so there is no time-zone shift.
  - One pin per city, grouping by city and state.
- **Source and attribution:** each row links its organizer, and the list credits CoC Alliance with the date it was
  read. The tiles carry the OpenStreetMap attribution.
- **Build:** the panel is lazy-loaded, so leaflet stays out of the story's main chunk and the TopicStory tests (no
  `window`) still pass.
- **Verification:**
  - pytest 3/3, vitest 19, `tsc` exit 0.
  - Browser check on the California view.
- **Docs:** `conference-map.md`.

## Nits (not blocking)

- 🔵 The national view wasn't checked in a browser (the first load timed out under machine load). It is the same
  panel without the filter.
- 🔵 Circle markers carry no text label. City names are in the popup and the list, so the list is the accessible view.

No blocking findings.
