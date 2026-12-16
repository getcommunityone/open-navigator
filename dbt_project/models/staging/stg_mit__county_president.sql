{{ config(materialized='view') }}

/*
    Staging: MIT Election Lab county presidential returns (#1260). One row per year x county x candidate.

    Types pinned here: year integer, county_fips 5-digit text, votes bigint. Some states report by vote mode (ELECTION
    DAY, EARLY, ABSENTEE, PROVISIONAL) instead of TOTAL. Where a county and candidate have a TOTAL row it is used as
    is; otherwise the modes are summed. Rows with no county FIPS (statewide write-ins, overseas) are dropped, never
    guessed. party_group is DEMOCRAT, REPUBLICAN or OTHER, from the source's party column.
*/

with source as (
    select
        year::integer                                  as year,
        upper(nullif(trim(state_po), ''))::text        as state_code,
        nullif(trim(county_name), '')::text            as county_name,
        nullif(trim(county_fips), '')::text            as county_fips,
        nullif(trim(candidate), '')::text              as candidate,
        upper(nullif(trim(party), ''))::text           as party,
        upper(coalesce(nullif(trim(mode), ''), 'TOTAL'))::text as mode,
        coalesce(candidatevotes, 0)::bigint            as candidatevotes,
        source_url::text                               as source_url
    from {{ source('bronze', 'bronze_mit_county_president') }}
    where upper(coalesce(office, 'US PRESIDENT')) = 'US PRESIDENT'
      and county_fips ~ '^[0-9]{5}$'
),

has_total as (
    select year, county_fips, candidate, party, bool_or(mode = 'TOTAL') as has_total
    from source
    group by year, county_fips, candidate, party
)

select
    s.year,
    s.county_fips,
    max(s.state_code)                                  as state_code,
    max(s.county_name)                                 as county_name,
    s.candidate,
    s.party,
    (case
        when s.party = 'DEMOCRAT' then 'DEMOCRAT'
        when s.party = 'REPUBLICAN' then 'REPUBLICAN'
        else 'OTHER'
    end)::text                                         as party_group,
    sum(s.candidatevotes)::bigint                      as candidate_votes,
    max(s.source_url)                                  as source_url
from source as s
join has_total as h using (year, county_fips, candidate, party)
where (h.has_total and s.mode = 'TOTAL') or not h.has_total
group by s.year, s.county_fips, s.candidate, s.party
