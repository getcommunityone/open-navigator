{{
  config(
    materialized='table',
    tags=['gold', 'jurisdictions', 'zip_lookup'],
    indexes=[
      {'columns': ['community_place_id'], 'unique': True},
      {'columns': ['jurisdiction_id'], 'type': 'btree'}
    ],
    post_hook="create index if not exists community_place_name_key_prefix on {{ this }} (name_key text_pattern_ops)"
  )
}}

/*
#5825: a community with a post office and no government of its own ("Buhl, Alabama", ZIP 35446), and the government its
people live under, so typing its name opens a page. The town search reads governments' names only, and never found these.

Grain: one row per post office name x state that no place in jurisdictions has in that state.

The government is the one holding at least 95% of the people of the name's ZIP codes, the share a ZIP lookup needs to
answer without asking (#2927): the most local one first (zip_jurisdiction_overlap's place layer, which is the county for homes
outside any city), else the county. A name whose people are split further is left out: we don't guess which half is meant.
A ZIP with no residents (post office boxes only) has no people to place, so a name with only such ZIPs is left out.

SOURCE: stg_hud__zip_post_office, zip_jurisdiction_overlap (Census 2020 blocks), jurisdictions.
*/

with offices as (
    select o.*
    from {{ ref('stg_hud__zip_post_office') }} as o
),

place_names as (
    select distinct state_code, {{ place_name_key('name') }} as name_key
    from {{ ref('jurisdictions') }}
    where name is not null
),

communities as (
    select o.*
    from offices as o
    left join place_names as p
        on p.state_code = o.state_code
       and p.name_key = o.name_key
    where p.name_key is null
      and o.name_key <> ''
),

people as (
    select
        c.state_code,
        c.name_key,
        z.layer,
        z.jurisdiction_id,
        sum(z.population) as population
    from communities as c
    inner join {{ ref('zip_jurisdiction_overlap') }} as z
        on z.zcta = c.zip
       and z.layer in ('place', 'county')
    group by 1, 2, 3, 4
),

shares as (
    select
        *,
        population::numeric / nullif(sum(population) over (partition by state_code, name_key, layer), 0) as population_share
    from people
),

chosen as (
    select distinct on (s.state_code, s.name_key)
        s.state_code,
        s.name_key,
        s.jurisdiction_id,
        s.population_share
    from shares as s
    inner join {{ ref('jurisdictions') }} as j
        on j.jurisdiction_id = s.jurisdiction_id
    where s.population_share >= 0.95
      and j.is_government
    order by s.state_code, s.name_key, (s.layer = 'place') desc, s.population_share desc, s.jurisdiction_id
),

named as (
    select
        state_code,
        name_key,
        min(post_office_name)            as community_name,
        array_agg(zip order by zip)      as zip_codes
    from communities
    group by 1, 2
)

select
    (lower(n.state_code) || ':' || n.name_key)::text as community_place_id,
    n.community_name::text                           as community_name,
    n.name_key::text                                 as name_key,
    n.state_code::text                               as state_code,
    j.state_name::text                               as state,
    c.jurisdiction_id::text                          as jurisdiction_id,
    round(c.population_share, 4)::numeric            as population_share,
    n.zip_codes::text[]                              as zip_codes
from named as n
inner join chosen as c
    on c.state_code = n.state_code
   and c.name_key = n.name_key
inner join {{ ref('jurisdictions') }} as j
    on j.jurisdiction_id = c.jurisdiction_id
