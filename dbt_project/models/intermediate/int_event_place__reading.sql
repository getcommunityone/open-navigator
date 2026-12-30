{{ config(materialized='view', tags=['intermediate', 'event-extraction', 'ai']) }}

/*
int_event_place__reading — each place a reading gives, with its meeting: what event_place stores (#5675).

GRAIN : one row per reading and place (extraction_key).
PK    : event_place_id.

event_place adds the rows it doesn't hold yet, and fills the ones it stored blank. A place given only in words gets the city
it names, else its meeting's, so it can be looked up. A county's meeting has no city: the county's name is used to look it up.
*/

with src as (
    select * from (
        select *, row_number() over (
            partition by source_event_id_place_id order by extracted_at desc, mention_count desc nulls last
        ) as _rn
        from {{ ref('bronze_places_from_ai') }}
    ) d where _rn = 1
),

analysis as (
    select id as analysis_id, event_id as legacy_event_id
    from {{ source('bronze', 'bronze_events_analysis_ai') }}
),

events as (
    select legacy_id, id as c1_event_id, state as state_code,
           jurisdiction_name, jurisdiction_type, city
    from {{ source('civic_core', 'civic_event') }}
),

-- Parent guard: only emit child rows whose analysis_id has a matching
-- event_meeting parent (satisfies the enforced FK; analysis-cache -> bronze
-- promotion can leave orphan child extractions without a meeting-level row).
meeting_keys as (
    -- Through the video, not the bronze id (#2691): bronze ids get renumbered.
    select analysis_source_id, event_meeting_id from {{ ref('int_event_meeting_key') }}
),

placed as (
    select s.*, mk.event_meeting_id, a.legacy_event_id, e.c1_event_id,
        e.state_code as meeting_state_code, e.jurisdiction_name, e.jurisdiction_type, e.city as meeting_city,
        s.normalized_address is null and s.geocode_query is null and s.raw_text is not null as is_words_only
    from src s
    join meeting_keys mk on mk.analysis_source_id = s.source_event_id
    left join analysis a on a.analysis_id = s.source_event_id
    left join events   e on e.legacy_id   = a.legacy_event_id
),

-- The city of a place given only in words (#5675): the one an address ends with ("12 Oak Street, Exampleville, AL 35000"),
-- else its meeting's. A county's meeting has no city, so its place keeps none.
cities as (
    select p.*,
        case when p.is_words_only then coalesce(
            case when p.place_type = 'street_address' and w.last_words ~ '^[A-Z][A-Za-z.''-]*[a-z.]( [A-Z][A-Za-z.''-]+){0,3}$'
                      and w.last_words !~* '\m(suite|unit|apt|apartment|building|floor|level|lot|block|store|north|south|east|west|northeast|northwest|southeast|southwest)\M'
                 then w.last_words end,
            p.meeting_city,
            case when p.jurisdiction_type is distinct from 'county' and p.jurisdiction_name !~* '\m(county|parish|borough|school|schools|district)\M'
                 then p.jurisdiction_name end
        ) end as worded_city
    from placed p
    cross join lateral (
        select btrim(regexp_replace(
            regexp_replace(
                regexp_replace(substring(p.raw_text from ',(.*)$'), '\s*\d{5}(-\d{4})?\s*$', ''),
                '(^|[,\s]+)(' || coalesce(p.meeting_state_code, '-') || '|' || coalesce({{ state_code_to_name('p.meeting_state_code') }}, '-') || ')[.\s]*$', ''
            ), '^.*,', ''
        )) as last_words
    ) w
)

select
    md5(s.source_event_id_place_id)             as event_place_id,
    s.source_event_id_place_id                  as extraction_key,
    s.event_meeting_id                          as analysis_id,
    s.legacy_event_id,
    s.c1_event_id,

    s.meeting_state_code                        as state_code,
    {{ state_code_to_name('s.meeting_state_code') }} as state,
    s.jurisdiction_name,
    s.jurisdiction_type,
    s.meeting_city                              as city,

    s.place_id,
    s.raw_text,
    s.normalized_address,
    s.place_type,
    s.street_address,
    coalesce(s.city, s.worded_city)             as place_city,
    coalesce(s.state_code, case when s.is_words_only then s.meeting_state_code end) as place_state_code,
    coalesce(s.geocode_query, case when s.is_words_only then concat_ws(', ',
        coalesce(s.street_address, s.raw_text), coalesce(s.worded_city, s.jurisdiction_name), s.meeting_state_code) end) as geocode_query,
    s.latitude,
    s.longitude,
    s.geocode_status,
    s.linked_decision_ids,
    s.linked_item_ids,
    s.mention_count,

    s.source_ai_model,
    s.extracted_at

from cities s
