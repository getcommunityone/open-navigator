---
title: Topic outcome counts mart (topic_outcome_count)
sidebar_label: Topic outcome counts
---

# Topic outcome counts (`topic_outcome_count`)

`GET /api/topics/{topic}/outcomes` (#1314) powers the outcome chain on every topic page (`meetings -> public -> actions -> bills -> linked_bills -> next`). Before #3533, `_topic_outcomes_uncached` ran 17 sequential queries on one connection (11 count/coverage queries + 6 example queries).

## Mart design

`gold.topic_outcome_count` (published as `public.topic_outcome_count` via `publish_public_serving`) precomputes every national and per-state count and coverage flag into one small indexed table (~18.6k rows, built in ~13 s).

- **Grain:** one row per `(topic_id, state_code, step, label)` where `n > 0`; `state_code` is `NULL` for national totals and a 2-letter US state code for state totals.
- **Primary key:** `topic_outcome_count_id` (`md5(topic_id::text || '|' || coalesce(state_code, '') || '|' || step || '|' || label)`), because Postgres primary key columns cannot be `NULL`.
- **Freshness:** `upcoming` (`item_date >= current_date`) and `pending_bills` (`year >= current_year - 1`) reflect `loaded_at`, so freshness tracks daily dbt rebuilds.
- **Foreign key:** `topic_id -> civicsearch_topic(topic_id)`.
- **Index:** btree on `(topic_id, state_code)`.

| `step` | `label` | Source |
|---|---|---|
| `meetings` | `total` | `data_center_meeting_mention` (minus `student_event_video`) for `data-centers`; `topic_meeting_year` for all other topics |
| `public_lean` | `against`, `for`, `split`, `silent`, `other` | `data_center_meeting_lean` / `topic_meeting_lean` via `PUBLIC_STANCE_SQL` (#1705) |
| `official_action` | raw outcome (`advanced`, `approved`, `blocked`, `denied`, `moratorium`, `tabled_or_deferred`, …) | `data_center_meeting_lean` / `topic_meeting_lean` excluding `excluded_no_item` |
| `bills` | bill `status` (`enacted`, `passed_chamber`, `pending`, `failed`, …) | `topic_legislation_bill` |
| `links` | `meetings`, `bills`, `method:<match_method>` | `meeting_bill_link` joined to `topic_legislation_bill` (same state for state rows) |
| `upcoming` | `upcoming`, `pending_bills`, `covered` | `topic_upcoming` (`item_date >= current_date`), pending bills from `topic_legislation_bill`, and national `covered = 1` for every curated topic, which `topic_upcoming`'s build always covers, or any topic with a row in it (#2633, #2672). A curated topic with nothing upcoming reads as a true 0, not "not tracked yet" |

## API query path and example-query optimizations

1. For national and state requests (`city` absent), `_topic_outcomes_uncached` reads `topic_outcome_count` in one query (`WHERE (t.query_id = $1 OR t.topic_id::text = $1) AND (c.state_code IS NULL OR c.state_code = $2)`), replacing 11 count and coverage queries (~2–18 ms). Example queries for 0-count steps are skipped.
2. City-scoped requests (and serving copies that have not published `topic_outcome_count` yet) fall back to the live queries.
3. Three missing btree indexes are maintained by `ensure_search_indexes`:
   - `gold.topic_transcript_link(topic_id, event_date DESC NULLS LAST, video_id)` paired with an `InitPlan` scalar subquery in `_MEETINGS_EX_SQL` (`3,082 ms -> 0.3 ms` on `homelessness-and-shelters`).
   - `gold.data_center_meeting_mention(video_id)` and `(meeting_date DESC NULLS LAST, video_id)` for data-center meeting/lean examples.
4. `WITH tb AS MATERIALIZED` in `_LINKS_CTE` prevents Postgres from choosing a catastrophic nested loop over `meeting_bill_link` on state-scoped `access-to-health-care` (`57,597 ms -> 75 ms`).

## Measured timings (local warehouse, 2026-12-15)

| Topic | Scope | Before (#3533) | After (#3533) |
|---|---|---:|---:|
| `homelessness-and-shelters` | National | 9,616 ms | 284 ms |
| `homelessness-and-shelters` | CA | 2,213 ms | 143 ms |
| `data-centers` | National | 8,191 ms | 719 ms |
| `data-centers` | CA | 3,878 ms | 279 ms |
| `access-to-health-care` | National | 4,165 ms | 541 ms |
| `access-to-health-care` | CA | 175,078 ms | 168 ms |
| `water-fluoridation` | National | — | 337 ms |
| `water-fluoridation` | CA | — | 120 ms |
| `short-term-rentals` | National | — | 555 ms |
| `short-term-rentals` | CA | — | 213 ms |
| `license-plate-readers` | National | — | 377 ms |
| `school-safety` | National | — | 238 ms |
