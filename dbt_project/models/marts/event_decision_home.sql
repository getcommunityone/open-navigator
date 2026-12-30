{{
    config(
        materialized='table',
        tags=['marts', 'event-extraction', 'geocode'],
        post_hook="{{ republish_home_views(['event_decision', 'item_interestingness', 'event_decision_home']) }}"
    )
}}

/*
    gold.event_decision_home (#5560): what an event_decision row is served with when it names a private home.

    GRAIN: one row per event_decision_id (its latest extraction). PK event_decision_id. event_decision itself keeps every id as it was read; the public view shows these instead
    (macros/served_home_area.sql). Every value here is safe to show: a home is its random home_id, never its address.

    primary_place_id, place_refs    a home is its home_id. A place with a digit in its id and no answer in event_place_home
                                    is left out: it may be a home nobody has checked.
    subject_id                      the home's home_id when the subject is written as the home's address.
    legislation_refs, financial_item_refs   without the ids that hold a home's address.
    primary_latitude, primary_longitude     the point inside the area of the home that is the main place.
    names_only_homes                every address the headline and statement give may be a home. public serves only these rows, with
                                    the area, is_called_home and no other column (core_lib.privacy.home_area writes the words).
    is_called_home                  the record calls every one of them a home. The API then says "a home" where an address was
                                    taken out, and "an address" for any other decision.
    tract_geoid, area_name          set only when those homes are all in one known tract. The name is their block's when they are all shown by
                                    one block, else the tract's (#5636): "an address in northeast Springfield near Main St and I-20 (ZIP 35404)".
*/

{%- set suffix = '(street|st|avenue|ave|road|rd|drive|dr|lane|ln|court|ct|boulevard|blvd|way|highway|hwy|place|pl|circle|cir|parkway|pkwy|terrace|trail)' %}
{#- An id written like an address ("rezoning_12_n_oak_st"), and one that holds this place's own address. A home's is looked for more
    widely, because an id can spell it another way: "12_to_14_n_oak", or "12_stonybrook" for "12 Stony Brook". #}
{%- set like_an_address = "'(^|_)[0-9]{1,6}[a-z]?_([a-z0-9]+_){1,4}" ~ suffix ~ "(_|$)'" %}
{%- set own_address = "'(^|[^0-9])' || house_number || '[a-z]?(_[a-z0-9]+)?_' || street_word || '(_|$)'" %}
{%- set home_address = "'(^|[^0-9])' || house_number || '[a-z]?_([a-z0-9]+_){0,3}' || street_word || case when length(street_word) < 4 then '(_|$)' else '' end" %}
{%- set any_home = "coalesce(s.home_like, 'no home')" %}
{%- set as_array = "case when jsonb_typeof({0}) = 'array' then {0} else '[]'::jsonb end" %}

with decisions as (
    select distinct on (event_decision_id)
        event_decision_id, extracted_at, analysis_id, state_code, nullif(btrim(primary_place_id), '') as primary_place_id,
        place_refs, subject_id, legislation_refs, financial_item_refs, concat_ws(' ', headline, decision_statement) as said
    from {{ ref('event_decision') }}
    order by event_decision_id, extracted_at desc
),

-- ord 0 is the main place
refs as (
    select d.event_decision_id, d.analysis_id, d.said, r.place_id, r.ord
    from decisions as d
    cross join lateral (
        select x.place_id, x.ord
        from jsonb_array_elements_text({{ as_array.format('d.place_refs') }}) with ordinality as x(place_id, ord)
        union all
        select d.primary_place_id, 0
    ) as r
    where r.place_id is not null
),

judged as (
    select
        r.event_decision_id, r.ord, h.is_home, h.is_called_home, h.home_id, h.house_number, h.street_word, h.tract_geoid, h.area_name,
        h.tract_area_name,
        h.latitude, h.longitude,
        case when h.is_home then h.home_id
             when h.is_home is not null or r.place_id !~ '\d' then r.place_id end as shown_id,
        h.house_number is not null and r.said ~ ('(^|[^0-9])' || h.house_number || '([^0-9]|$)') as is_said
    from refs as r
    left join {{ ref('event_place_home') }} as h on h.analysis_id = r.analysis_id and h.place_id = r.place_id
),

shown as (
    select
        event_decision_id,
        max(shown_id) filter (where ord = 0)                                              as primary_place_id,
        bool_or(ord = 0 and (is_home or shown_id is null))                                as primary_is_hidden,
        max(latitude) filter (where ord = 0 and is_home)                                  as primary_latitude,
        max(longitude) filter (where ord = 0 and is_home)                                 as primary_longitude,
        jsonb_agg(shown_id order by ord) filter (where ord > 0 and shown_id is not null)  as place_refs,
        bool_and(is_home) filter (where is_said)                                          as names_only_homes,
        bool_and(is_called_home) filter (where is_said)                                   as is_called_home,
        case when bool_and(is_home and tract_geoid is not null) filter (where is_said)
              and count(distinct tract_geoid) filter (where is_said) = 1
             then max(tract_geoid) filter (where is_said) end                              as tract_geoid,
        case when count(distinct area_name) filter (where is_said) = 1 then max(area_name) filter (where is_said)
             else max(tract_area_name) filter (where is_said) end                         as area_name,
        -- the addresses its places have, to find them in the decision's other ids
        coalesce(jsonb_agg(jsonb_build_object('id', home_id, 'like', {{ home_address }})) filter (where is_home), '[]') as homes,
        string_agg({{ home_address }}, '|') filter (where is_home)                                                     as home_like,
        string_agg({{ own_address }}, '|') filter (where not is_home)                                                  as public_like
    from judged
    group by event_decision_id
)

select
    d.event_decision_id::text                                                             as event_decision_id,
    d.extracted_at::timestamp                                                             as extracted_at,
    d.state_code::text                                                                    as state_code,
    s.primary_place_id::text                                                              as primary_place_id,
    coalesce(s.primary_is_hidden, false)::boolean                                         as primary_is_hidden,
    case when jsonb_typeof(d.place_refs) = 'array' then coalesce(s.place_refs, '[]'::jsonb) end as place_refs,
    case
        when d.subject_id !~ '\d' then d.subject_id
        when d.subject_id ~ {{ any_home }} then (
            select min(h ->> 'id') from jsonb_array_elements(s.homes) as h where d.subject_id ~ (h ->> 'like')
        )
        when d.subject_id !~ {{ like_an_address }} or d.subject_id ~ coalesce(s.public_like, 'no public place') then d.subject_id
    end::text                                                                             as subject_id,
{%- for column in ['legislation_refs', 'financial_item_refs'] %}
    case when jsonb_typeof(d.{{ column }}) = 'array' then (
        select coalesce(jsonb_agg(e.ref order by e.ord), '[]'::jsonb)
        from (select x.ref, x.ord, btrim(x.ref::text, '"') as id
              from jsonb_array_elements(d.{{ column }}) with ordinality as x(ref, ord)) as e
        where e.id !~ {{ any_home }} and (e.id !~ {{ like_an_address }} or e.id ~ coalesce(s.public_like, 'no public place'))
    ) end                                                                                 as {{ column }},
{%- endfor %}
    s.primary_latitude::double precision                                                  as primary_latitude,
    s.primary_longitude::double precision                                                 as primary_longitude,
    s.tract_geoid::text                                                                   as tract_geoid,
    case when s.tract_geoid is not null then s.area_name end::text                        as area_name,
    coalesce(s.names_only_homes, false)::boolean                                          as names_only_homes,
    coalesce(s.names_only_homes and s.is_called_home, false)::boolean                     as is_called_home
from decisions as d
left join shown as s on s.event_decision_id = d.event_decision_id
