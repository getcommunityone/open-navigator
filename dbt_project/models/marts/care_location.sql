{#- Indexes use dbt's indexes config (named per build), as homeless_resource does (#2900). -#}
{{ config(
    materialized='table',
    indexes=[
        {'columns': ['kind'], 'type': 'btree'},
        {'columns': ['state_code'], 'type': 'btree'},
        {'columns': ['latitude', 'longitude'], 'type': 'btree'},
        {'columns': ['zip'], 'type': 'btree'},
    ]
) }}

/*
    public.care_location — places to get care, for the Access to health care map's "Care locations" layer (#3128).
    Grain: one row per location. Kinds:
      * health_center: HRSA-funded health center sites (public.homeless_resource, resource_type = 'health_center'),
        the sites today's layer draws (#2960). Placed in a county as homeless_resource places them.
      * hospital: HIFLD hospitals (staging.stg_hifld__location, organization_type = 'hospital'), placed in a county by
        point-in-polygon on the Census county boundaries, the same way.
      * treatment (SAMHSA FindTreatment.gov) is NOT here yet: it is served only after #2588 records the terms check.
        Until then the layer draws two kinds and its legend names two.
    Only rows with coordinates are here: a location we can't place on the map isn't drawn or counted by the layer.
    A health center whose location is withheld is left out.

    PK : care_location_id = '<source>:<source id>' ('hrsa:<site key>', 'hifld:<source_id>')
    FK : jurisdiction_id -> jurisdictions (the county the location is in, when it can be placed)
*/

with health_center as (
    select
        r.resource_id                       as care_location_id,
        'health_center'                     as kind,
        r.name,
        r.address,
        r.city,
        r.state_code,
        r.zip,
        r.latitude,
        r.longitude,
        r.phone,
        r.website_url,
        'hrsa'                              as source,
        r.source_url,
        r.last_updated_at                   as source_updated_at,
        r.county_jurisdiction_id            as jurisdiction_id
    from {{ ref('homeless_resource') }} as r
    where r.resource_type = 'health_center'
      and not coalesce(r.location_withheld, false)
      and r.latitude is not null and r.longitude is not null
),

hospital_pt as (
    select
        'hifld:' || h.source_id             as care_location_id,
        'hospital'                          as kind,
        h.name,
        h.address,
        h.city,
        upper(h.state)                      as state_code,
        h.zip,
        h.latitude,
        h.longitude,
        h.telephone                         as phone,
        h.website                           as website_url,
        'hifld'                             as source,
        null::text                          as source_url,
        h.source_ingested_at                as source_updated_at,
        ST_SetSRID(ST_MakePoint(h.longitude, h.latitude), 4326) as geom_pt
    from {{ ref('stg_hifld__location') }} as h
    where h.organization_type = 'hospital'
      and h.source_id is not null
      and h.name is not null
      and h.latitude between -90 and 90
      and h.longitude between -180 and 180
),

hospital_county as (
    select distinct on (p.care_location_id) p.care_location_id, b.geoid
    from hospital_pt as p
    inner join {{ ref('stg_census_boundary') }} as b on b.layer = 'county' and ST_Intersects(b.geom, p.geom_pt)
    order by p.care_location_id, b.geoid
),

county_j as (
    select geoid, min(jurisdiction_id) as jurisdiction_id
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'county'
    group by geoid
),

hospital as (
    select
        p.care_location_id, p.kind, p.name, p.address, p.city, p.state_code, p.zip, p.latitude, p.longitude,
        p.phone, p.website_url, p.source, p.source_url, p.source_updated_at,
        cj.jurisdiction_id
    from hospital_pt as p
    left join hospital_county as hc on hc.care_location_id = p.care_location_id
    left join county_j as cj on cj.geoid = hc.geoid
),

unioned as (
    select * from health_center
    union all
    select * from hospital
),

-- one row per id (a source id repeated in a raw load keeps its first row)
deduped as (
    select distinct on (care_location_id) *
    from unioned
    order by care_location_id, source_updated_at desc nulls last
)

select
    care_location_id::text                          as care_location_id,
    kind::text                                      as kind,
    name::text                                      as name,
    address::text                                   as address,
    city::text                                      as city,
    state_code::text                                as state_code,
    {{ state_code_to_name('state_code') }}::text    as state,
    zip::text                                       as zip,
    latitude::double precision                      as latitude,
    longitude::double precision                     as longitude,
    phone::text                                     as phone,
    website_url::text                               as website_url,
    source::text                                    as source,
    source_url::text                                as source_url,
    source_updated_at::timestamptz                  as source_updated_at,
    jurisdiction_id::text                           as jurisdiction_id
from deduped
