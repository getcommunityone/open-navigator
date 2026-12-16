{#- the citation Harvard Dataverse shows for the release we load (version 20, CC0 1.0); update it with the file -#}
{%- set election_citation = 'MIT Election Data and Science Lab, 2018, "County Presidential Election Returns 2000-2024", https://doi.org/10.7910/DVN/VOQCHQ, Harvard Dataverse, V20, UNF:6:xvsJJxrfXMIvzAuDYlfvVw== [fileUNF]' -%}
{{ config(materialized='table', tags=['county_context'],
          indexes=[{'columns': ['jurisdiction_id'], 'unique': True}, {'columns': ['state_code']}]) }}

/*
    One row per county (#1260): the 2024 presidential vote shares and the USDA rural-urban code, for the red vs blue
    and rural vs urban splits of data center comments (epic #1232).

    Grain: one row per 5-digit county FIPS that matches a county row in jurisdictions (PK county_fips; FK
    jurisdiction_id). A county with neither a 2024 result nor a RUCC code has no row. A county with one but not the
    other keeps the missing columns null: nothing is filled in.

    - dem_share and rep_share: the Democratic and Republican candidates' votes / all presidential votes cast in the
      county (every candidate, every mode summed in staging), 0 to 1.
    - margin_pts: (rep_share - dem_share) x 100, so positive is a Republican lead and negative a Democratic lead.
      "Heavily" red or blue is |margin_pts| >= 15 (epic #1232); this model doesn't label it.
    - rucc_2023 and rural_urban: from stg_usda__rucc (1 to 3 urban, 4 to 9 rural).

    - election_citation: the data citation the source asks for (CC0 1.0, credit by citation). Anything that shows the vote
      columns shows it too.

    Data center comments reach this table through their jurisdiction's county: a county comment by its own
    jurisdiction_id, a city or town comment through jurisdiction_county_crosswalk.county_fips.
*/

with votes as (
    select
        county_fips,
        max(state_code)                                                     as state_code,
        sum(candidate_votes)                                                as total_votes,
        sum(candidate_votes) filter (where party_group = 'DEMOCRAT')        as dem_votes,
        sum(candidate_votes) filter (where party_group = 'REPUBLICAN')      as rep_votes,
        max(source_url)                                                     as election_source_url
    from {{ ref('stg_mit__county_president') }}
    where year = 2024
    group by county_fips
),

shares as (
    select
        county_fips,
        state_code,
        total_votes,
        coalesce(dem_votes, 0)::numeric / nullif(total_votes, 0)            as dem_share,
        coalesce(rep_votes, 0)::numeric / nullif(total_votes, 0)            as rep_share,
        election_source_url
    from votes
),

counties as (
    select jurisdiction_id, fips_code, state_code, state_name
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'county' and fips_code ~ '^[0-9]{5}$'
),

combined as (
    select
        coalesce(s.county_fips, r.county_fips)                              as county_fips,
        s.total_votes,
        s.dem_share,
        s.rep_share,
        s.election_source_url,
        r.rucc_2023,
        r.rural_urban,
        r.source_url                                                        as rucc_source_url
    from shares as s
    full outer join {{ ref('stg_usda__rucc') }} as r on r.county_fips = s.county_fips
)

select
    c.county_fips::text                                                     as county_fips,
    j.jurisdiction_id::text                                                 as jurisdiction_id,
    j.state_code::text                                                      as state_code,
    {{ state_code_to_name('j.state_code') }}::text                          as state,
    c.total_votes::bigint                                                   as total_votes_2024,
    round(c.dem_share, 4)::numeric(5, 4)                                    as dem_share,
    round(c.rep_share, 4)::numeric(5, 4)                                    as rep_share,
    round((c.rep_share - c.dem_share) * 100, 1)::numeric(5, 1)              as margin_pts,
    c.rucc_2023::integer                                                    as rucc_2023,
    c.rural_urban::text                                                     as rural_urban,
    c.election_source_url::text                                             as election_source_url,
    case when c.election_source_url is not null then '{{ election_citation }}' end::text as election_citation,
    c.rucc_source_url::text                                                 as rucc_source_url
from combined as c
join counties as j on j.fips_code = c.county_fips
