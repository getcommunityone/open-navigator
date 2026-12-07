---
pr: 2178
issue: 2105
branch: feat/2105-ballot-measures-panel
reviewer: claude (agent /pr-review)
reviewed_at: 2026-12-06
verdict: approve-with-nits
---

# PR #2178 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/2105-ballot-measures-panel`, `Closes #2105`; the issue has all four parts. The
  contract change (a story screen instead of a Compare-menu toggle) is in a dated comment on the issue. The
  unfinished parts are split out as #2172 (mart status and freshness) and #2173 (disagreement list).
- **Scans:**
  - No secrets.
  - No personal data: statewide measures are public records.
  - No warehouse changes: read-only API over existing `public` views.
  - No fabricated data. Every number comes from `ballot_measure_result`. A missing result is shown as "Result not
    loaded", never as a pass or a fail. Test fixtures stay in tests.
- **Correctness:**
  - `measure_status` ignores the mart's `is_upcoming`, which is wrong for 627 past rows, and uses the election date.
    Tests cover a 1911 row and a future year with no date.
  - `DISTINCT ON (ballot_measure_result_id)` gives one row per measure even when two terms matched it. Counts are
    taken over the whole scope before `limit`.
  - Unknown topic → 404, bad state → 400. An unpublished view → 200 with `available: false`, the same as the other
    topic routes.
  - The screen drops through the existing `planTopicScreens` empty path, so the quality report names it. A city
    scope reads its state's measures, and the context line says so.
- **UX rules:**
  - The scope label matches the filter ("· California" / "· National").
  - Match evidence: each measure shows its matched term.
  - Pass and fail are written in words and ink, not the map's teal and red, so they can't be read as the meeting
    for/against colours.
- **Verification:**
  - pytest 6/6, vitest 32 across the touched suites, `tsc` exit 0.
  - Live check against the warehouse: homelessness 16 measures, traffic safety 2.
  - Browser check on the branch: California and national homelessness show the screen; data centers drops it.
- **Docs:** `ballot-measures-data.md` documents the screen, the status rule and why the two signals are kept apart.

## Nits (not blocking)

- 🔵 The source link goes to the NCSL database home page, not the measure's own page, because the export has none.
  Tracked with the freshness work in #2172.
- 🔵 Keyword links can be loose (Maine's 2002 "School Revolving Renovation Fund Bonds" matched "homeless" in its
  summary). The matched term is shown, so a reader can judge, but the term rules in `ballot_measure_topic_term` could
  be tightened.

No blocking findings.
