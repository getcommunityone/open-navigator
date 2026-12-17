{{ config(
    materialized='table',
    indexes=[{'columns': ['jurisdiction_id'], 'type': 'btree'}]
) }}

/*
    public.council_district — a city's council districts, from the city's own published map (#4218).
    Grain: one row per district. A reader taps the town map, or uses the device's location, and the page finds the
    district in the browser, so the point never leaves the device.

    The shape and the fields come from the layer listed in the law_area_boundary_layer seed with
    boundary_kind = 'council_district'. Cities name their fields differently, so each field is read from the names
    cities use (Tuscaloosa: district_id, rep_name, district_email, district_phone, url, polling_station, polling_notes).
    A seat the layer marks vacant has no member. The member is matched to our roster by name within the place's
    current council seats; no match leaves person_id null, never a guess.

    PK : council_district_id = '<jurisdiction_id>:<district number, or the layer's feature id>'
    FK : jurisdiction_id -> jurisdictions
*/

with b as (
    select * from {{ ref('stg_law_area_boundary') }}
    where boundary_kind = 'council_district'
),

fields as (
    select
        b.jurisdiction_id,
        b.feature_id,
        b.area_name,
        b.map_url,
        b.last_seen_at,
        b.geom,
        nullif(btrim(coalesce(
            b.properties ->> 'district_id', b.properties ->> 'district', b.properties ->> 'DISTRICT',
            b.properties ->> 'ward', b.properties ->> 'WARD'
        )), '')                                                                     as district_key,
        nullif(btrim(coalesce(
            b.properties ->> 'rep_name', b.properties ->> 'council_member', b.properties ->> 'councilmember',
            b.properties ->> 'representative', b.properties ->> 'member_name'
        )), '')                                                                     as rep_name,
        nullif(btrim(coalesce(b.properties ->> 'district_email', b.properties ->> 'email')), '')
                                                                                    as contact_email,
        nullif(btrim(coalesce(b.properties ->> 'district_phone', b.properties ->> 'phone')), '')
                                                                                    as contact_phone,
        nullif(btrim(coalesce(b.properties ->> 'url', b.properties ->> 'website')), '')
                                                                                    as district_url,
        nullif(btrim(b.properties ->> 'polling_station'), '')                       as polling_place,
        nullif(btrim(b.properties ->> 'polling_notes'), '')                         as polling_note
    from b
),

named as (
    select
        f.*,
        f.rep_name is null or f.rep_name ~* '^\s*(vacant|vacancy|tbd|none)\s*$'    as is_vacant,
        -- "Joseph Eatmon, Sr." and "Joseph Eatmon Sr" are one name: letters only, without a generational suffix.
        regexp_replace(
            regexp_replace(lower(coalesce(f.rep_name, '')), '[,.]?\s+(sr|jr|ii|iii|iv)\.?\s*$', ''),
            '[^a-z]', '', 'g')                                                      as name_key
    from fields as f
),

seat as (
    select distinct on (m.jurisdiction_id, k.name_key)
        m.jurisdiction_id, k.name_key, m.person_id
    from {{ ref('body_membership') }} as m
    join {{ ref('governing_body') }} as g on g.governing_body_id = m.governing_body_id and g.is_primary
    cross join lateral (
        select regexp_replace(
            regexp_replace(lower(m.member_name), '[,.]?\s+(sr|jr|ii|iii|iv)\.?\s*$', ''),
            '[^a-z]', '', 'g') as name_key
    ) as k
    where m.is_current and m.person_id is not null
    order by m.jurisdiction_id, k.name_key, m.person_id
)

select
    (n.jurisdiction_id || ':' || coalesce(n.district_key, n.feature_id))::text    as council_district_id,
    n.jurisdiction_id::text                                                         as jurisdiction_id,
    j.name::text                                                                    as jurisdiction_name,
    j.state_code::text                                                              as state_code,
    j.state_name::text                                                              as state,
    case when n.district_key ~ '^\d+$' then n.district_key::integer end             as district_number,
    coalesce(
        case when n.district_key ~ '^\d+$' then 'District ' || n.district_key end,
        n.area_name, 'District ' || n.district_key
    )::text                                                                         as district_label,
    n.is_vacant::boolean                                                            as is_vacant,
    case when not n.is_vacant then n.rep_name end::text                             as member_name,
    case when not n.is_vacant then s.person_id end::text                            as person_id,
    n.contact_email::text                                                           as contact_email,
    n.contact_phone::text                                                           as contact_phone,
    n.district_url::text                                                            as district_url,
    n.polling_place::text                                                           as polling_place,
    n.polling_note::text                                                            as polling_note,
    -- About 5 m at the edges: enough to tell which side of a street a house is on, at a fraction of the points.
    ST_AsGeoJSON(ST_MakeValid(ST_SimplifyPreserveTopology(n.geom, 0.00005)), 5)::jsonb as geometry,
    -- A point inside the district for its number; the middle of its box can fall outside an odd shape.
    round(ST_Y(ST_PointOnSurface(n.geom))::numeric, 5)::double precision           as label_lat,
    round(ST_X(ST_PointOnSurface(n.geom))::numeric, 5)::double precision           as label_lon,
    n.map_url::text                                                                 as source_map_url,
    n.last_seen_at::timestamptz                                                     as read_at
from named as n
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = n.jurisdiction_id
left join seat as s on s.jurisdiction_id = n.jurisdiction_id and s.name_key = n.name_key and n.name_key <> ''
where not ST_IsEmpty(n.geom)
