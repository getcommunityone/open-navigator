{{ config(materialized='view') }}

/*
    Staging: local groups organizing against Flock cameras, as listed by DeFlock at https://deflock.org/groups
    (#2235). Newest batch only (one batch = one saved copy of the page); one row per group. Only what the page
    states: state is the heading as shown ("Alabama", "Canada - Ontario"), area the city or area text, link_url
    the group's own link. Nothing is filled in.
*/

with latest as (
    select *
    from {{ source('bronze', 'bronze_deflock_group') }}
    where scrape_batch_id = (
        select scrape_batch_id
        from {{ source('bronze', 'bronze_deflock_group') }}
        order by fetched_at desc, scrape_batch_id
        limit 1
    )
)

select
    group_key::text                         as group_key,
    nullif(btrim(name), '')::text           as name,
    nullif(btrim(state), '')::text          as state,
    nullif(btrim(area), '')::text           as area,
    nullif(btrim(country), '')::text        as country,
    nullif(btrim(link_url), '')::text       as link_url,
    nullif(btrim(link_kind), '')::text      as link_kind,
    source_url::text                        as source_url,
    fetched_at::timestamptz                 as fetched_at
from latest
where nullif(btrim(name), '') is not null
  and nullif(btrim(state), '') is not null
