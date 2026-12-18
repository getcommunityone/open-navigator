/*
    Staging: the boundaries a government publishes for the areas its law names (#3102).
    Source: bronze.bronze_law_area_boundary, landed by ingestion.law_areas.boundaries from the layers in the
    law_area_boundary_layer seed. Grain: one row per (layer_id, feature_id) in each layer's latest read.

    Every feature of one read carries the same last_seen_at, so a feature the government has since removed keeps its
    old date in bronze and is left out here.
*/

with latest as (
    select layer_id, max(last_seen_at) as read_at
    from {{ source('bronze', 'bronze_law_area_boundary') }}
    group by layer_id
)

select
    b.layer_id,
    b.feature_id,
    l.jurisdiction_id,
    l.boundary_kind,
    nullif(btrim(b.properties ->> nullif(l.name_field, '')), '')    as area_name,
    l.map_url,
    b.properties,
    b.last_seen_at,
    ST_CollectionExtract(
        ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(b.geometry::text), 4326)), 3
    )                                                               as geom
from {{ source('bronze', 'bronze_law_area_boundary') }} as b
join latest on latest.layer_id = b.layer_id and latest.read_at = b.last_seen_at
join {{ ref('law_area_boundary_layer') }} as l on l.layer_id = b.layer_id
where b.geometry ->> 'type' in ('Polygon', 'MultiPolygon')
