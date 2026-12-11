---
pr: 3172
issue: 2866
branch: fix/2866-meeting-bodies-match-search
title: "fix(api): /api/meetings/bodies counts only meetings search can list"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: fix(api): /api/meetings/bodies counts only meetings search can list

## Summary

Closes #2866. `GET /api/meetings/bodies` counted every `meeting_body_type` row whose jurisdiction name contained the
city. Search's meeting count (`count_events`) lists only analysed meetings and not-yet-analysed transcript videos,
matched by exact jurisdiction or city name. The endpoint now counts those same two legs, with the same place match and
dedup, and looks each meeting's body up by `video_id` (the view's primary key, so the join is 1:1). A body that search
can't list is left out. The response shape is unchanged. The Body dropdown shows counts again, and the governed doc
`meeting-body-filter.md` is updated.

## Rubric

| Rule | Result |
|---|---|
| Issue first | Branch `fix/2866-…`, body `Closes #2866`; the issue has all four parts |
| Conventional Commits | yes, with trailers |
| No fabricated data | Counts come from the warehouse; the stand-in numbers are only in tests |
| New Python in `packages/` | n/a (API route change only, nothing in `scripts/`) |
| dbt for transformations | No new transformation. A query-time filter and count over served `public` views |
| Docs with the change | `web_docs/docs/development/meeting-body-filter.md` |
| Scans (secrets, personal data, privacy, destructive) | clean |

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nit

1. The place predicates (state, exact city name, transcript dedup) are now written three times: in
   `search_events_pg`, in `count_events` and in `list_meeting_bodies`. Only the new db test
   (`tests/db/test_meeting_bodies_match_search_2866.py`) stops them drifting apart. A shared builder in
   `search_postgres` would make the equality hold by construction.
2. `jurisdiction_id` now filters on the body row's `jurisdiction_id`. A searchable meeting with no body row then drops
   out of `meetings_total`. Search has no `jurisdiction_id`, so nothing can disagree, and the site sends only state
   and city.
3. The fix was not run on the real warehouse. The issue's Tuscaloosa figures were not reproduced, and query time on
   the full `event_documents` was not measured. It scans the same rows that `count_events` scans for one body.

## Verification

- The db test failed before the fix: `other_board` was listed, and the county's committee meeting matched through
  `ILIKE`. It passes after.
- Whole backend with db tests: 5900 passed, 97 skipped. vitest: 2371 passed.
- `count_events` swallows errors and returns 0. The test still asserts the real non-zero counts (council 3, total 6),
  so a broken query can't pass as equal zeros.

## Verdict

**approve-with-nits**

## Coordinator review (overnight loop, 2026-12-11 03:5x CST)

Took over after 60+ idle minutes. CI required checks were green on the previous head; bot verdict approve-with-nits, no blocking findings. Read the diff and timed the new query on the local warehouse: warm, CA 0.24 s and AL 0.85 s (5.5 s cold on first touch), against 17 ms for the old single-table group-by. meeting_body_type is one row per video_id (341,886 rows, 341,886 distinct), so the LEFT JOIN cannot double count. Nit: watch the cold-cache time on the body dropdown; a cached count per state would bring it back under 100 ms if it shows up as slow.

Coordinator verdict: approve-with-nits.
