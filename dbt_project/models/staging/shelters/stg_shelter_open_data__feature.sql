/*
    Staging: shelters from government open-data ArcGIS layers (#2310).
    Source: bronze.bronze_shelter_open_data_feature, landed by ingestion.shelters.open_data from
    the layers in the shelter_open_data_layer seed. Grain: one row per (layer_id, feature_id).

    Each publisher names its fields differently, so the seed says which property holds the
    name, address and phone. City and ZIP are read from the usual ArcGIS names when present.
    A polygon (a shelter site drawn as a parcel) is placed at a point on its surface.
    Coordinates outside the U.S. box (lat 17..72, lon -180..-64) are null.
    withhold_location comes from the seed (a domestic violence shelter layer); this model
    keeps everything, and the served mart drops the address and coordinates.
*/

with layer as (
    select * from {{ ref('shelter_open_data_layer') }}
),

feat as (
    select
        f.layer_id,
        f.feature_id,
        f.properties as p,
        case when f.geometry ->> 'type' in ('Point', 'Polygon', 'MultiPolygon', 'MultiPoint')
            then ST_PointOnSurface(ST_SetSRID(ST_GeomFromGeoJSON(f.geometry::text), 4326)) end as pt,
        f.last_seen_at
    from {{ source('bronze', 'bronze_shelter_open_data_feature') }} as f
),

typed as (
    select
        feat.layer_id,
        feat.feature_id,
        nullif(btrim(feat.p ->> nullif(l.name_field, '')), '')                         as name,
        nullif(btrim(feat.p ->> nullif(l.address_field, '')), '')                      as address,
        nullif(btrim(coalesce(feat.p ->> 'City', feat.p ->> 'CITY', feat.p ->> 'city')), '') as city,
        coalesce(feat.p ->> 'ZIP', feat.p ->> 'Zip', feat.p ->> 'zip', feat.p ->> 'ZIPCODE',
                 feat.p ->> 'Zip_Code', feat.p ->> 'zipcode')                         as zip_raw,
        nullif(btrim(feat.p ->> nullif(l.phone_field, '')), '')                        as phone,
        -- The layer's own words about the place (categories, population, notes). The mart reads
        -- them for tags and to withhold domestic violence services' locations.
        nullif(concat_ws(' · ',
            nullif(btrim(coalesce(feat.p ->> 'description', feat.p ->> 'Description', feat.p ->> 'DESCRIPTION')), ''),
            nullif(btrim(feat.p ->> 'cat1'), ''), nullif(btrim(feat.p ->> 'cat2'), ''), nullif(btrim(feat.p ->> 'cat3'), ''),
            nullif(btrim(feat.p ->> 'Type_1'), ''),
            nullif(btrim(feat.p ->> 'USER_Housing_Type'), ''),
            nullif(btrim(feat.p ->> 'USER_Population_Served'), ''),
            nullif(btrim(feat.p ->> 'USER_Notes___Special_Features'), '')
        ), '')                                                                        as description,
        coalesce(feat.p ->> 'URL', feat.p ->> 'url', feat.p ->> 'Website', feat.p ->> 'WEBSITE',
                 feat.p ->> 'website')                                                as url_raw,
        ST_Y(feat.pt)                                                                 as lat,
        ST_X(feat.pt)                                                                 as lon,
        l.publisher,
        l.jurisdiction_name,
        l.state_code,
        l.layer_url,
        l.license_or_terms,
        l.withhold_location,
        feat.last_seen_at
    from feat
    inner join layer as l on l.layer_id = feat.layer_id
)

select
    layer_id,
    feature_id,
    name,
    address,
    case when city !~ '^[0-9]' then initcap(city) end                                  as city,
    state_code,
    case when btrim(zip_raw) ~ '^[0-9]{5}' then left(btrim(zip_raw), 5) end            as zip,
    phone,
    description,
    case when btrim(url_raw) ~* '^https?://' then btrim(url_raw) end                   as website_url,
    case when lat between 17 and 72 and lon between -180 and -64 then lat end         as latitude,
    case when lat between 17 and 72 and lon between -180 and -64 then lon end         as longitude,
    publisher,
    jurisdiction_name,
    layer_url,
    license_or_terms,
    withhold_location,
    last_seen_at
from typed
