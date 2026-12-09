---
pr: 2696
issue: 2691
verdict: approve-with-nits
---

# PR #2696 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `fix/2691-event-meeting-stable-id`, `Closes #2691`. The issue has all four parts, and the contract addition (`int_event_meeting_key`) is recorded as a dated comment.
- **Scans:** no secrets, no fabricated data, no personal data. No data is deleted by the PR. The 8 wrong `event_decision` rows are left for an owner-run, backed-up delete, not for the code.
- **Correctness:**
  - `event_meeting` keeps every existing id. New videos get `max + row_number()` within one statement, so ids can't collide, and a video already present is skipped (`not exists` on `{{ this }}`).
  - The children inner-join `int_event_meeting_key` on the bronze id and take `event_meeting_id` from it, so every child row's meeting has the same video as its analysis. The FK guard is kept: no key, no row.
  - `event_organization` first/last seen map through the key. Gated videos have no meeting row, so they still map to null.
  - Verified on the local warehouse: 9 new meetings at 82080–82088, child counts only grew, and all relationships tests passed.
- **Docs:** decision page `event-meeting-stable-ids.md`. Remaining readers are tracked in #2695.
- **Data rules:** keys explicit (PK plus FK tests on the new model). No dim_/fact_ names.

## Nits (non-blocking)
- A candidate row with a null `video_id` is always treated as new, so re-extracting it adds a row. Gold has 0 such rows today.
- A re-analysis of a video already in `event_meeting` doesn't refresh that row's summary. Its children attach to the existing meeting. This matches the append-only design; a later merge strategy could refresh it.

No blocking findings.
