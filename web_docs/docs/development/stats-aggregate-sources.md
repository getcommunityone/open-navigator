---
title: "/api/stats aggregate sources"
description: "Why gold.jurisdiction_state_aggregate counts recorded meetings from event_documents and bills from gold.bills, plus the three breakdown objects (#3404)."
---

# `/api/stats` aggregate sources (#3404)

## Decision

`gold.jurisdiction_state_aggregate` (served by `GET /api/stats`) counts:

- **`events_count`**: recorded meetings with a transcript from `gold.event_documents` (`WHERE document_type = 'transcript'`), replacing `bronze.bronze_events_localview`.
- **`bills_count`**: OpenStates bills from `gold.bills` (national counts all rows; state rows group by `state_code`), replacing `bronze.bronze_bills`.
- **`legislation_by_type`**: counts from `gold.legislative_item` keyed by `(level, item_type)` (`state_bill`, `state_resolution`, `ballot_measure`, `local_ordinance`, `local_resolution`).
- **`organizations_by_type`**: counts from `gold.mdm_organization` (`WHERE last_seen_year >= 2024`) keyed by `org_type`.
- **`events_by_kind`**: counts across five served marts (`meetings_with_transcript` from `gold.event_documents`, `meetings_read_in_full` from `gold.meeting_reading`, `votes_recorded` from `gold.meeting_reading_vote`, `organization_events` from `gold.organization_event`, and `public_venue_events` from `gold.venue_event`).

Each breakdown column is a JSONB object mapping kind name to positive integer; any kind with zero rows is omitted rather than serialized as a stand-in `0`.

## Why `gold.event_documents` for `events_count`

We evaluated three candidates for `events_count`:

1. **`gold.event_documents` (`document_type = 'transcript'`)** — **chosen.**
   - Served gold mart (`public.event_documents`) uniting all transcribed meetings across LocalView, YouTube captions, and OpenPublica.
   - One row per distinct `video_id` (356,679 transcripts as of 2026-12-14), matching the pitch deck status slide (`web_docs/deck/slides/11-status.html` and `12-counts.html`, #3403).
   - Matches `events_by_kind.meetings_with_transcript` exactly so the top-level `events` count and its breakdown agree.
2. **`gold.event`** — not chosen.
   - Only unions CDP and LocalView (153,235 rows), leaving out YouTube-discovered channels and OpenPublica transcripts.
3. **`intermediate.int_recorded_meeting`** — not chosen.
   - Intermediate model (not a served gold mart) and drops undated or future-dated transcripts (~10.8k rows) that are still searchable in `event_documents`.

## Related

- Issue [#3404](https://github.com/getcommunityone/open-navigator/issues/3404)
- Issue [#3403](https://github.com/getcommunityone/open-navigator/issues/3403) (pitch deck status figures)
- [dbt Stats & Data Pipeline](../dbt/stats-pipeline.md)
