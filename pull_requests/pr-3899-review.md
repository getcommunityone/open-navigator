---
pr: 3899
branch: feat/841-publish-event-meeting-type
issue: 841
commit: 50447172c
verdict: approve-with-nits
reviewed_at: 2026-12-15
---

# Review of PR #3899 — `feat(dbt): publish event_meeting_type to the public serving layer`

**Verdict:** `approve-with-nits`

## Summary
PR #3899 publishes a narrow, contracted dbt mart `event_meeting_type` (5,343 rows, 520 kB) to `public` (`publish_public_serving.sql`) and Neon (`CIVIC_SERVING` in `sync_public_to_neon.py`), regenerates the ODCS/ODPS contracts, switches `api/meeting_type.py` to read `event_meeting_type` while preserving the `meeting_type_available()` rollout guard (#840), and updates unit tests (19/19 `meeting_type` tests and 131/131 `hosting` tests pass) and development docs.

## Blocking Findings
None.

## Should-Fix Findings
None.

## Nits
1. `web_docs/docs/development/neon-serving-scope.md:66`: `event_meeting_type` could sit in its own standalone paragraph rather than under the #1286 comment/speaker list.
2. `dbt_project/models/marts/event_meeting_type.sql:5`: The unique index on `event_meeting_id` is redundant with the `primary_key` constraint in `_schema_event_meeting_type.yml`.
3. `dbt_project/models/marts/_schema_event_meeting_type.yml`: FK to `event_meeting.event_meeting_id` is declared via dbt `relationships` test (matching sibling `event_*` tables and populating ODCS).
