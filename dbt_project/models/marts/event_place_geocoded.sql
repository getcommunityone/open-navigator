{{
    config(
        materialized='table',
        tags=['marts', 'event-extraction', 'ai', 'geocode'],
        indexes=[
            {'columns': ['latitude', 'longitude'], 'type': 'btree'},
            {'columns': ['place_id', 'analysis_id'], 'type': 'btree'},
            {'columns': ['event_place_id', 'extracted_at'], 'type': 'btree'},
        ],
        post_hook="{{ republish_home_views(['event_place_geocoded']) }}"
    )
}}

/*
public.event_place_geocoded — event_place enriched with cached geocodes.

WHY materialized as an indexed table (#5947):
  event_place is native range-partitioned (14 partitions, ~98k rows) and APPEND-only.
  When this model was a view, every My block / Near home lookup scanned all partitions,
  ran regexp_replace over every row, and joined bronze.place_geocode_cache + gold.event_place_home
  (~1.26s warm on local Postgres, with zero spatial index). gold.event_place_home is already a
  table refreshed by dbt, so materializing event_place_geocoded lets Postgres index
  (latitude, longitude), (place_id, analysis_id), and (event_place_id, extracted_at), and lets
  Lakebase publishes (#4337) inherit those indexes.

KEY: joins on the cache's geocode_key, which is defined as
  lower(collapse-whitespace(coalesce(normalized_address, geocode_query, raw_text)))
  — reproduced verbatim here so the join matches the cache loader's key.

COALESCE precedence: existing event_place.latitude/longitude WIN; the cache only
fills gaps (and only where cache.geocode_status = 'ok'). geocode_source records
where the surfaced coordinate came from ('extract' | the cache's geocode_source |
NULL when still ungeocoded).
*/

with ep as (
    select
        *,
        -- Place-like types that may surface Nominatim/Census cache coordinates (#497).
        -- Non-place extraction noise (year, currency, person, …) kept in the cache is
        -- not joined onto the map. Keep in sync with
        -- ingestion.geocode.backfill_places.NOMINATIM_PLACE_TYPES (+ street_address).
        coalesce(place_type in (
            'street_address',
            'facility', 'corridor', 'neighborhood', 'subdivision', 'intersection',
            'city', 'campus', 'park', 'bridge', 'street', 'region', 'state',
            'county', 'municipality', 'country', 'jurisdiction', 'parcel',
            'school', 'infrastructure', 'incorporated_municipality',
            'natural_feature', 'natural_resource', 'development',
            'body_of_water', 'river', 'continent', 'government_agency'
        ), false) as is_place_like,
        lower(regexp_replace(
            trim(coalesce(normalized_address, geocode_query, raw_text)),
            '\s+', ' ', 'g'
        )) as geocode_key
    from {{ ref('event_place') }}
),

cache as (
    select
        geocode_key,
        latitude       as cache_latitude,
        longitude      as cache_longitude,
        geocode_source as cache_geocode_source
    from {{ source('bronze', 'place_geocode_cache') }}
    where geocode_status = 'ok'
)

select
    ep.event_place_id,
    ep.extraction_key,
    ep.analysis_id,
    ep.legacy_event_id,
    ep.c1_event_id,

    ep.state_code,
    ep.state,
    ep.jurisdiction_name,
    ep.jurisdiction_type,
    ep.city,

    ep.place_id,
    ep.raw_text,
    ep.normalized_address,
    ep.place_type,
    ep.street_address,
    ep.place_city,
    ep.place_state_code,
    ep.geocode_query,

    -- existing coordinates win; cache only fills gaps for place-like types
    coalesce(
        ep.latitude,
        case when ep.is_place_like then c.cache_latitude end
    ) as latitude,
    coalesce(
        ep.longitude,
        case when ep.is_place_like then c.cache_longitude end
    ) as longitude,

    -- provenance of the surfaced coordinate
    case
        when ep.latitude is not null and ep.longitude is not null then 'extract'
        when ep.is_place_like
             and c.cache_latitude is not null and c.cache_longitude is not null
            then coalesce(c.cache_geocode_source, 'geocode_cache')
        else null
    end                                       as geocode_source,

    ep.geocode_status,
    ep.linked_decision_ids,
    ep.linked_item_ids,
    ep.mention_count,

    ep.source_ai_model,
    ep.extracted_at
from ep
left join cache c on c.geocode_key = ep.geocode_key
