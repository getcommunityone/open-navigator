{{ config(materialized='table', tags=['marts', 'data_centers', 'ballot', 'serving']) }}

/*
    Local data center ballot measures (#2146). Grain: one row per measure (state | jurisdiction | election date |
    title). 56 decided or pending measures from Ballotpedia's 2026 list plus the proposals that did not make the
    ballot (status did_not_qualify). Every row cites Ballotpedia (source_dataset, source_url). Votes are null until
    results exist. jurisdiction_id is set only when exactly one place matches the name in the state (a city beats
    a town of the same name); otherwise it stays null rather than guessed.
*/

with seed as (
    select
        *,
        lower(regexp_replace(jurisdiction_name, '^(city|town|village|borough|township) of ', '', 'i')) as match_name
    from {{ ref('ballot_measure_data_center_seed') }}
),

cand as (
    select s.measure_key, j.jurisdiction_id, j.jurisdiction_type
    from seed as s
    inner join {{ ref('jurisdictions') }} as j
        on j.state_code = s.state_code
       and j.jurisdiction_type in ('city', 'town', 'county')
       and lower(j.name) = s.match_name
),

pick as (
    select
        measure_key,
        case
            when count(*) filter (where jurisdiction_type = 'city') = 1
                then (array_agg(jurisdiction_id) filter (where jurisdiction_type = 'city'))[1]
            when count(*) = 1 then (array_agg(jurisdiction_id))[1]
        end as jurisdiction_id
    from cand
    group by measure_key
)

select
    s.measure_key::text                       as measure_key,
    s.state_code::text                        as state_code,
    s.state::text                             as state,
    s.jurisdiction_name::text                 as jurisdiction_name,
    p.jurisdiction_id::text                   as jurisdiction_id,
    s.election_date::date                     as election_date,
    extract(year from s.election_date)::integer as election_year,
    s.measure_title::text                     as measure_title,
    s.measure_type::text                      as measure_type,
    s.policy::text                            as policy,
    s.yes_votes::integer                      as yes_votes,
    s.no_votes::integer                       as no_votes,
    s.status::text                            as status,
    s.winning_side::text                      as winning_side,
    s.status_reason::text                     as status_reason,
    s.source_dataset::text                    as source_dataset,
    s.source_url::text                        as source_url,
    s.primary_source_url::text                as primary_source_url
from seed as s
left join pick as p on p.measure_key = s.measure_key
