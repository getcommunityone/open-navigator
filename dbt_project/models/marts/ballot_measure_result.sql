{{
    config(
        materialized='table',
        on_schema_change='fail',
        indexes=[
          {'columns': ["state_code", "election_year"], 'type': 'btree'}
        ],
        tags=['marts', 'ballot_measures', 'ncsl', 'serving'],
        contract={'enforced': true}
    )
}}

/*
public.ballot_measure_result - STATEWIDE ballot measures and how they came out (#2105).

SOURCE : stg_powerbi__ballot_measure (NCSL Ballot Measures Database export,
         bronze.bronze_ballot_measures_powerbi). The raw export repeats each
         measure once per NCSL topic (TOPICDESCRIPTION); this model collapses
         those rows and keeps the topics as text[].

GRAIN  : one row per statewide measure per election:
         (state_code, election_year, measure_title, ballot_label).
PK     : ballot_measure_result_id = md5(state_code|election_year|title|ballot_label).
FK     : state_code -> jurisdictions.jurisdiction_id (state rows; jurisdiction_id = state code).

RESULT : passed = PassFailCalculation (Pass/Fail), NULL when undecided.
         yes_share = the yes fraction 0-1 (raw PercentageVote), NULL when absent.
         is_upcoming = no pass/fail yet. NOTE the snapshot is from 2026-05-24, so
         2026 measures still read as upcoming until the NCSL export is re-scraped.
DATE   : election_date is derived only for General elections (first Tuesday after
         the first Monday in November); NULL for primaries/specials (not in source).
Not a dim_/fact_ model; the older ballot_measures / fct_ballot_measures_civic marts
are a different source (NIST/Ballotpedia) and are untouched.
*/

with

src as (
    select * from {{ ref('stg_powerbi__ballot_measure') }}
    where state_code is not null
      and election_year is not null
      and measure_title is not null
      -- FK to jurisdictions: keeps states + DC; American Samoa (no jurisdictions row) is dropped.
      and state_code in (select jurisdiction_id from {{ ref('jurisdictions') }})
),

collapsed as (
    select
        state_code,
        min(state)                                          as state,
        election_year::integer                              as election_year,
        measure_title,
        coalesce(ballot_label, '')                          as ballot_label,
        (array_agg(election_kind order by election_kind))[1] as election_kind,
        (array_agg(measure_summary order by length(measure_summary) desc nulls last))[1] as measure_summary,
        (array_agg(measure_type order by measure_type))[1]  as measure_type,
        array_remove(array_agg(distinct ncsl_topic), null)  as ncsl_topics,
        bool_or(lower(outcome) = 'pass')                    as any_pass,
        bool_or(lower(outcome) = 'fail')                    as any_fail,
        max(yes_percent)                                    as yes_share,
        max(source_url)                                     as source_url
    from src
    group by state_code, election_year::integer, measure_title, coalesce(ballot_label, '')
)

select
    md5(state_code || '|' || election_year::text || '|' || measure_title || '|' || ballot_label)
                                                            as ballot_measure_result_id,
    state_code::text                                        as state_code,
    state::text                                             as state,
    election_year,
    case
        when election_kind = 'General' then
            make_date(election_year, 11, 1)
              + ((8 - extract(isodow from make_date(election_year, 11, 1))::int) % 7) + 1
    end                                                     as election_date,
    measure_title::text                                     as measure_title,
    measure_summary::text                                   as measure_summary,
    measure_type::text                                      as measure_type,
    nullif(ballot_label, '')::text                          as ballot_label,
    ncsl_topics::text[]                                     as ncsl_topics,
    case
        when any_pass and not any_fail then true
        when any_fail and not any_pass then false
    end                                                     as passed,
    yes_share::numeric                                      as yes_share,
    not (any_pass or any_fail)                              as is_upcoming,
    source_url::text                                        as source_url
from collapsed
