/*
    Staging: the numbers a government itself gave for licenses in use (#4050, #4060), from both places they are kept:
    the seed place_license_count (read by us) and bronze.bronze_place_license_count (a city's reply to a reader,
    confirmed in the review queue, ingestion.city_questions). Grain: one row per place, topic, kind of area and date.
    On the same date a reply confirmed in the queue wins, because it is the later check.
*/

with both_sources as (
    select jurisdiction_id, topic_slug, area_kind, counted_on, license_count, what_counted, source_url, 2 as pick
    from {{ ref('place_license_count') }}
    union all
    select jurisdiction_id, topic_slug, area_kind, counted_on, license_count, what_counted, source_url, 1
    from {{ source('bronze', 'bronze_place_license_count') }}
)

select distinct on (jurisdiction_id, topic_slug, area_kind, counted_on)
    jurisdiction_id, topic_slug, area_kind, counted_on, license_count, what_counted, source_url
from both_sources
order by jurisdiction_id, topic_slug, area_kind, counted_on, pick
