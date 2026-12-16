{{ config(
    materialized='table',
    indexes=[{'columns': ['topic_slug', 'state_code'], 'type': 'btree'}]
) }}

/*
    public.place_law_area — the areas inside a place where its own law treats a topic differently (#3102).
    Grain: one row per area. Short-term rentals in Tuscaloosa come first: each historic district, the Tourist Overlay,
    and the rest of the city, each with the rule its zoning ordinance sets.

    The rule comes from the place_law_area_rule seed (read from the enacted code, with its section and link); the shape
    comes from the government's own map layers. Areas never overlap: a historic district is cut out of the overlay, and
    both are cut out of the city, the order the ordinance itself uses ("Within the Tourist Overlay Boundary but outside
    a historic district"). Land outside the city limits has no row, because the section covers only the city.
    A rule that holds everywhere in the place (area_kind = 'everywhere') has no shape.

    PK : place_law_area_id = '<jurisdiction_id>:<topic_slug>:<area_kind>:<feature id or all>'
    FK : jurisdiction_id -> jurisdictions
*/

with b as (
    select * from {{ ref('stg_law_area_boundary') }}
),

historic as (
    select jurisdiction_id, ST_Union(geom) as geom
    from b where boundary_kind in ('historic_district', 'historic_overlay') group by 1
),

overlay as (
    select jurisdiction_id, ST_Union(geom) as geom from b where boundary_kind = 'tourist_overlay' group by 1
),

city as (
    -- City limits follow every parcel (1.2 MB of points for Tuscaloosa), so the outer edge is drawn to within about
    -- 5 m. The edges between areas are cut from the published shapes and stay exact.
    select jurisdiction_id, ST_MakeValid(ST_SimplifyPreserveTopology(ST_Union(geom), 0.00005)) as geom
    from b where boundary_kind = 'city_limits' group by 1
),

named_historic as (
    select jurisdiction_id, ST_Union(geom) as geom from b where boundary_kind = 'historic_district' group by 1
),

area as (
    select jurisdiction_id, 'historic_district' as area_kind, feature_id, area_name, geom
    from b where boundary_kind = 'historic_district'
    union all
    -- Land the zoning map puts in the historic overlay but no named district covers: the same rule, with no name.
    select h.jurisdiction_id, 'historic_district', 'overlay', null, coalesce(ST_Difference(h.geom, n.geom), h.geom)
    from historic as h left join named_historic as n using (jurisdiction_id)
    union all
    select o.jurisdiction_id, 'tourist_overlay', 'all', null,
           ST_Intersection(
               case when h.geom is null then o.geom else ST_Difference(o.geom, h.geom) end,
               c.geom)
    from overlay as o
    join city as c using (jurisdiction_id)
    left join historic as h using (jurisdiction_id)
    union all
    select c.jurisdiction_id, 'rest_of_city', 'all', null,
           ST_Difference(c.geom, ST_Union(coalesce(o.geom, 'SRID=4326;POLYGON EMPTY'::geometry),
                                          coalesce(h.geom, 'SRID=4326;POLYGON EMPTY'::geometry)))
    from city as c
    left join overlay as o using (jurisdiction_id)
    left join historic as h using (jurisdiction_id)
),

shaped as (
    select jurisdiction_id, area_kind, feature_id, area_name, ST_CollectionExtract(geom, 3) as geom
    from area
),

source_map as (
    select jurisdiction_id, min(map_url) as map_url, min(last_seen_at) as read_at from b group by 1
)

select
    (r.jurisdiction_id || ':' || r.topic_slug || ':' || r.area_kind || ':' || coalesce(s.feature_id, 'all'))::text
                                                as place_law_area_id,
    r.jurisdiction_id::text                     as jurisdiction_id,
    j.name::text                                as jurisdiction_name,
    j.state_code::text                          as state_code,
    j.state_name::text                          as state,
    r.topic_slug::text                          as topic_slug,
    r.area_kind::text                           as area_kind,
    r.area_label::text                          as area_label,
    s.area_name::text                           as area_name,
    r.rule_type::text                           as rule_type,
    t.label::text                               as rule_label,
    t.palette_key::text                         as palette_key,
    r.rule_text::text                           as rule_text,
    nullif(btrim(r.limit_text), '')::text       as limit_text,
    r.section_cite::text                        as section_cite,
    r.law_url::text                             as law_url,
    r.law_effective_on::date                    as law_effective_on,
    r.checked_on::date                          as checked_on,
    r.decided_by::text                          as decided_by,
    r.sort_order::integer                       as sort_order,
    case when s.geom is not null then ST_AsGeoJSON(s.geom, 5)::jsonb end
                                                as geometry,
    m.map_url::text                             as boundary_map_url,
    m.read_at::timestamptz                      as boundary_read_at
from {{ ref('place_law_area_rule') }} as r
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = r.jurisdiction_id
join {{ ref('law_rule_type') }} as t on t.topic_slug = r.topic_slug and t.rule_type = r.rule_type
left join shaped as s
    on s.jurisdiction_id = r.jurisdiction_id and s.area_kind = r.area_kind and not ST_IsEmpty(s.geom)
left join source_map as m on m.jurisdiction_id = r.jurisdiction_id
-- An area whose boundary is missing is left out: with no shape it would read as a rule for the whole place.
where s.geom is not null or r.area_kind = 'everywhere'
