{{ config(materialized='table') }}

/*
    public.ballot_measure_location (#2110): one row per jurisdiction (a state or
    a county) whose ballot-measure page passed the known-answer test.

    A run of `ingestion.ballot_locations.validate` checks past measures against
    the finder's candidate pages and records the page that named the most of
    them (chosen_url) and whether it passed the bar (90% statewide). Only scopes
    that passed appear here: below the bar a location is "not found", never
    guessed, so it has no row. recall = matched_cases / cases from the per-case
    rows. A county scope joins to its county jurisdiction by state and name
    ("Jefferson" = "Jefferson", "Jefferson County", "Jefferson Parish" or
    "Jefferson Borough"); one that matches no county is left out.
*/

with

checks as (
    select * from {{ ref('stg_ballot_location__validation') }}
),

runs as (
    select
        scope,
        scope_level,
        state_code,
        county_name,
        max(chosen_url)                               as url,
        bool_and(passes_bar)                          as passes_bar,
        count(*)::integer                             as cases,
        count(*) filter (where matched)::integer      as matched_cases,
        max(checked_at)                               as validated_at
    from checks
    group by scope, scope_level, state_code, county_name
),

passed as (
    select * from runs
    where passes_bar and url is not null and cases > 0
),

states as (
    select jurisdiction_id, state_code, coalesce(state_name, name) as state
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'state'
),

county_match as (
    select
        p.scope,
        j.jurisdiction_id,
        row_number() over (
            partition by p.scope
            order by (lower(j.name) = lower(p.county_name)) desc, j.jurisdiction_id
        ) as rn
    from passed p
    join {{ ref('jurisdictions') }} j
        on j.jurisdiction_type = 'county'
       and j.state_code = p.state_code
       and lower(j.name) in (
            lower(p.county_name),
            lower(p.county_name) || ' county',
            lower(p.county_name) || ' parish',
            lower(p.county_name) || ' borough'
       )
    where p.scope_level = 'county'
),

final as (
    select
        md5(p.scope)                                                     as ballot_measure_location_id,
        p.scope,
        p.scope_level,
        case when p.scope_level = 'state' then s.jurisdiction_id else cm.jurisdiction_id end
                                                                         as jurisdiction_id,
        p.state_code::text                                               as state_code,
        s.state::text                                                    as state,
        p.url,
        round(p.matched_cases::numeric / p.cases, 4)                     as recall,
        p.cases,
        p.matched_cases,
        p.validated_at
    from passed p
    join states s on s.state_code = p.state_code
    left join county_match cm on cm.scope = p.scope and cm.rn = 1
    where p.scope_level = 'state' or cm.jurisdiction_id is not null
)

select * from final
