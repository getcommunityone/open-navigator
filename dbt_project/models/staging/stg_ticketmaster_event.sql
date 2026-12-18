{{ config(materialized='view') }}

/*
    Staging: Ticketmaster events (#4556), typed from bronze.bronze_ticketmaster_event. One row per event.
    on_latest_read is true when the venue's most recent read returned the event; an event the venue no longer lists is
    false. A taken-down event (bronze_ticketmaster_removed) is left out. Genre, sub-genre, type and sub-type come from
    the primary classification in the raw reply.
*/

select
    e.ticketmaster_event_id::text                    as ticketmaster_event_id,
    nullif(btrim(e.name), '')::text                  as name,
    nullif(btrim(e.event_url), '')::text             as event_url,
    e.local_date::date                               as local_date,
    case when e.local_time ~ '^([01][0-9]|2[0-3]):[0-5][0-9]$' then e.local_time end::text as local_time,
    coalesce(e.date_tbd, false)                      as date_tbd,
    lower(nullif(btrim(e.status_code), ''))::text    as status_code,
    e.ticketmaster_venue_id::text                    as ticketmaster_venue_id,
    nullif(btrim(e.classification_segment), '')::text as classification_segment,
    nullif(btrim(c.cls #>> '{genre,name}'), '')::text     as classification_genre,
    nullif(btrim(c.cls #>> '{subGenre,name}'), '')::text  as classification_sub_genre,
    nullif(btrim(c.cls #>> '{type,name}'), '')::text      as classification_type,
    nullif(btrim(c.cls #>> '{subType,name}'), '')::text   as classification_sub_type,
    nullif(ca.all_text, '')::text                         as classification_all,
    (r.read_at is not null and e.venue_read_at = r.read_at) as on_latest_read,
    e.fetched_at::timestamptz                        as fetched_at,
    e.first_fetched_at::timestamptz                  as first_fetched_at
from {{ source('bronze', 'bronze_ticketmaster_event') }} as e
left join {{ source('bronze', 'bronze_ticketmaster_venue_read') }} as r on r.ticketmaster_venue_id = e.ticketmaster_venue_id
-- The primary classification (or the first), from the raw reply.
left join lateral (
    select x as cls
    from jsonb_array_elements(case when jsonb_typeof(e.raw -> 'classifications') = 'array'
                                   then e.raw -> 'classifications' else '[]'::jsonb end) with ordinality as t(x, n)
    order by coalesce((x ->> 'primary') = 'true', false) desc, n
    limit 1
) as c on true
-- Every classification name (segment, genre, sub-genre, type, sub-type) across all of the event's classifications.
left join lateral (
    select lower(string_agg(v, ' | ')) as all_text
    from jsonb_array_elements(case when jsonb_typeof(e.raw -> 'classifications') = 'array'
                                   then e.raw -> 'classifications' else '[]'::jsonb end) as t(x),
         lateral (values (x #>> '{segment,name}'), (x #>> '{genre,name}'), (x #>> '{subGenre,name}'),
                         (x #>> '{type,name}'), (x #>> '{subType,name}')) as f(v)
    where v is not null
) as ca on true
where not exists (
    select 1 from {{ source('bronze', 'bronze_ticketmaster_removed') }} as x
    where x.ticketmaster_event_id = e.ticketmaster_event_id
)
