{{ config(materialized='view') }}

/*
    Staging: what each local anti-Flock group's own website says about itself (#2237). One row per group (the
    newest read of its link). description is the page's meta description or first paragraph, at most 300
    characters, with emails and phone numbers already stripped. Nothing is filled in.

    The bronze table is created by `python -m ingestion.deflock.group_sites` the first time it runs. Until then this
    view is empty (typed nulls), so the mart `alpr_local_group` keeps building with a null description.
*/

{% set site_rel = adapter.get_relation(database=target.database, schema='bronze', identifier='bronze_deflock_group_site') %}

{% if site_rel is none %}
select
    null::text         as group_key,
    null::text         as url,
    null::text         as description,
    null::jsonb        as events,
    null::integer      as http_status,
    null::text         as source_url,
    null::timestamptz  as fetched_at
where false
{% else %}
select distinct on (group_key)
    group_key::text                             as group_key,
    url::text                                   as url,
    nullif(btrim(description), '')::text        as description,
    events::jsonb                               as events,
    http_status::integer                        as http_status,
    source_url::text                            as source_url,
    fetched_at::timestamptz                     as fetched_at
from {{ source('bronze', 'bronze_deflock_group_site') }}
order by group_key, fetched_at desc, url
{% endif %}
