{{ config(materialized='view') }}
/*
    The buildings found near each HIFLD hospital (#2564). Grain: one row per (hospital, building).
    Empty, not missing, until `python -m ingestion.structures.near_points --points hospital` has run, so dbt still builds.
*/
{%- set src = source('bronze', 'bronze_hospital_structure_candidate') -%}
{%- set src_exists = execute and adapter.get_relation(
        database=src.database, schema=src.schema, identifier=src.identifier) is not none %}

{%- if src_exists %}
select
    hifld_hospital_id::text as hifld_hospital_id,
    structure_uuid::text    as structure_uuid,
    radius_m::integer       as radius_m,
    fetched_at::timestamptz as fetched_at
from {{ src }}
{%- else %}
{%- do log("stg_hospital_structure_candidate: bronze.bronze_hospital_structure_candidate is not loaded; no hospital outlines yet", info=True) if execute %}
select
    null::text as hifld_hospital_id, null::text as structure_uuid,
    null::integer as radius_m, null::timestamptz as fetched_at
where false
{%- endif %}
