{{ config(materialized='table', tags=['marts', 'data_centers', 'serving']) }}

/*
    Community action on data centers: moratoriums, zoning limits, denials, lawsuits, bills and more (#2136).
    Grain: one row per action. From datacentertracker.org (CC BY 4.0); every row carries source_dataset,
    citation_url and license, and the owner requires that citation wherever the data appears. Private people
    named in the text are shortened to "First L." in the seed. jurisdiction_id is set only for local actions
    where exactly one place matches the name in the state (a city beats a town); statewide and federal actions
    leave it null. government_source_count counts cited .gov / .us / legislature pages (data_center_community_action_source).
*/

with seed as (
    select
        *,
        lower(regexp_replace(jurisdiction, '^(city|town|village|borough|township) of ', '', 'i')) as match_name
    from {{ ref('data_center_community_action_seed') }}
),

cand as (
    select s.action_key, j.jurisdiction_id, j.jurisdiction_type
    from seed as s
    inner join {{ ref('jurisdictions') }} as j
        on s.scope = 'local'
       and j.state_code = s.state_code
       and j.jurisdiction_type in ('city', 'town', 'county')
       and lower(j.name) = s.match_name
),

pick as (
    select
        action_key,
        case
            when count(*) filter (where jurisdiction_type = 'city') = 1
                then (array_agg(jurisdiction_id) filter (where jurisdiction_type = 'city'))[1]
            when count(*) = 1 then (array_agg(jurisdiction_id))[1]
        end as jurisdiction_id
    from cand
    group by action_key
)

select
    s.action_key::text                          as action_key,
    s.action_date::date                         as action_date,
    s.state_code::text                          as state_code,
    s.state::text                               as state,
    s.jurisdiction::text                        as jurisdiction_name,
    p.jurisdiction_id::text                     as jurisdiction_id,
    s.county::text                              as county,
    s.county_lean::text                         as county_lean,
    s.scope::text                               as scope,
    s.action_type::text                         as action_type,
    s.issue_category::text                      as issue_category,
    s.objective::text                           as objective,
    s.authority_level::text                     as authority_level,
    s.status::text                              as status,
    s.community_outcome::text                   as community_outcome,
    s.hyperscaler::text                         as hyperscaler,
    s.company::text                             as company,
    s.project_name::text                        as project_name,
    s.investment_million_usd::numeric           as investment_million_usd,
    s.megawatts::numeric                        as megawatts,
    s.acreage::numeric                          as acreage,
    s.sponsors::text                            as sponsors,
    s.opposition_groups::text                   as opposition_groups,
    s.summary::text                             as summary,
    s.opposition_website::text                  as opposition_website,
    s.opposition_facebook::text                 as opposition_facebook,
    s.opposition_instagram::text                as opposition_instagram,
    s.petition_url::text                        as petition_url,
    s.petition_signatures::integer              as petition_signatures,
    s.source_count::integer                     as source_count,
    s.government_source_count::integer          as government_source_count,
    s.source_dataset::text                      as source_dataset,
    s.citation_url::text                        as citation_url,
    s.license::text                             as license
from seed as s
left join pick as p on p.action_key = s.action_key
