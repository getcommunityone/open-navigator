{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'place_loc_name'],
        contract={'enforced': true}
    )
}}

/*
    place_loc_name (#4756): a place's Library of Congress name heading, one row per jurisdiction, such as
    "Courtland (Ala.)" or "Riverside County (Calif.)". Libraries and the Internet Archive catalogue government
    documents under these headings, so the heading lets us match those documents to our places.

    - The ID comes from the place's Wikidata item (P244, stg_wikidata__place_loc_id); the heading from the ID's own
      record on id.loc.gov (stg_loc__name_authority), never from a model.
    - Places only: a county joins on its 5-digit geoid, a city on its 7-digit Census place geoid, as place_nickname.
    - When Wikidata gives a place more than one ID that resolves, the lowest ID is used, so the choice is stable, and
      the rest are listed in other_loc_ids.
*/

with ids as (
    select i.wikidata_id, i.loc_id, i.geoid, i.place_kind, a.loc_name, a.loc_url, a.fetched_at
    from {{ ref('stg_wikidata__place_loc_id') }} i
    join {{ ref('stg_loc__name_authority') }} a on a.loc_id = i.loc_id
    where i.geoid is not null
),

place as (
    select jurisdiction_id, geoid, jurisdiction_category
    from {{ ref('jurisdictions') }}
    where jurisdiction_category in ('county', 'municipality')
),

matched as (
    select p.jurisdiction_id, n.wikidata_id, n.loc_id, n.loc_name, n.loc_url, n.fetched_at
    from ids n
    join place p
        on p.geoid = n.geoid
       and p.jurisdiction_category = case n.place_kind when 'county' then 'county' when 'city' then 'municipality' end
),

chosen as (
    select distinct on (jurisdiction_id) jurisdiction_id, wikidata_id, loc_id, loc_name, loc_url, fetched_at
    from matched
    order by jurisdiction_id, loc_id, wikidata_id
),

others as (
    select m.jurisdiction_id, array_agg(distinct m.loc_id order by m.loc_id) as other_loc_ids
    from matched m
    join chosen c on c.jurisdiction_id = m.jurisdiction_id and m.loc_id <> c.loc_id
    group by m.jurisdiction_id
)

select
    c.jurisdiction_id::text                                          as jurisdiction_id,
    c.loc_name::text                                                 as loc_name,
    c.loc_id::text                                                   as loc_id,
    c.loc_url::text                                                  as loc_url,
    coalesce(o.other_loc_ids, array[]::text[])::text[]               as other_loc_ids,
    c.wikidata_id::text                                              as wikidata_id,
    c.fetched_at::timestamptz                                        as fetched_at
from chosen c
left join others o on o.jurisdiction_id = c.jurisdiction_id
