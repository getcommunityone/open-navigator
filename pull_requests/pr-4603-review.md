---
pr: 4603
verdict: approve-with-nits
---

# Review of PR #4603 (feat(meetings): every posted upcoming meeting, #4571)

Scans (secrets, fabricated data, personal data, destructive changes, neutrality): clean. Every figure comes from the warehouse; an empty list stays empty.

## Verified against the local warehouse (read-only)
- `gold.jurisdictions` has 85,656 rows, all `jurisdiction_id` distinct. `gold.platform_meeting` has 37,889 rows with 37,889 distinct, never-null `platform_meeting_id`. Agenda rows are unique on `event_meeting_document_id` (1,176 of 1,176).
- `source_key` cannot repeat: platform ids and agenda ids are unique, and YouTube is `distinct on (video_id)`. The final `rn = 1` also leaves one row per group, so `upcoming_meeting_id = md5(source_key)` is a safe primary key.
- FK: 0 in-window platform rows have a `jurisdiction_id` missing from `jurisdictions`. The inner join to `place` drops any such row anyway. `platform_meeting_id` and `event_meeting_document_id` come straight from the referenced tables.
- Types match the schema yml: `meeting_date` and `doc_date` are `date`, `fetched_at` and `created_at` are `timestamp` cast to `timestamptz`, and `event_date` is `date`. The not_null columns are covered by the where clauses: `source_url` falls back to `portal`, and the `coalesce(agenda_url, detail_url, portal) is not null` filter keeps it from being null.
- Fallback: asyncpg raises `UndefinedTableError` (SQLSTATE 42P01) from `conn.fetch` for a missing relation. The route calls it outside a transaction, so the connection stays usable. `TOPIC_UPCOMING_SQL` keeps the old de-duplication, and the new `source_label` and `agenda_url` columns are selected.
- Field rename: the only web consumers are `townUpcomingMeetings.ts`, `TownComingUp.tsx` and its test, and all are updated. `conversion_events.py` and `meeting_calendar.py` only take an id string. In `api.types.ts` `agenda_url` is optional, so the TypeScript is consistent.

## Findings

### Should fix
None blocking merge.

### Nits
1. `dbt_project/models/marts/upcoming_meeting.sql` (`keyed.same_key`): dedupe only collapses rows whose body or title text matches. Of 1,176 future agenda rows, 260 share a place and day with a platform meeting, but only 208 also share a body name by a rough match. Up to about 50 can therefore show twice, for example "Regular Meeting" against "City Council". The doc states the rule, so this is accepted coverage. Consider a follow-up `action-item` issue to match on date alone when one side has no body name.
2. `upcoming_meeting.sql` (`same_key`): a row with no body name and no title gets the empty key. 185 future platform rows have both blank, so two untitled meetings on one day at one place collapse into one. This is minor, but consider keying on `source_key` when `same_key = ''`.
3. `upcoming_meeting.sql` (`candidates`): a livestream is dropped when the place has any posted meeting that day, even for a different body. A second body's livestream on a two-meeting day is lost. This is a deliberate trade-off, and the doc says so.
4. `web_app/src/api/townUpcomingMeetings.ts:33`: `source_url` now holds the agenda link, but `source_label` stays 'Meeting notice'. It is cosmetic.
5. `web_app/src/lib/api.types.ts`: the diff also drops the `thumbnail_url` description. That comes from an unrelated generated-file drift, so regenerate against current main.
6. `api/routes/meeting_calendar.py`: the second lookup runs a second query on every `topic_upcoming` miss. The cost is negligible and it only affects the ICS route.

Checks (CI, pytest, ruff, tsc, `dbt ls`) were not run in this review; the SQL was exercised only as read-only SELECTs against gold, not by building the model.


## Nits fixed in this PR

- 1: an agenda a platform meeting already links is now dropped by its link, whatever each source calls the body.
- 2: a row with no body or title keeps its own key, so two untitled meetings on one day stay two.
- 4: `source_label` reads "Agenda" when the link is the agenda.

Nit 3 (a livestream left out on a day with any posted meeting) is the documented trade-off. Nit 5 is generated-file drift from main's current schema.
