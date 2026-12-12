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
         ballot_status (#2172) = passed | failed | upcoming | result_not_loaded.
         upcoming only when there is no result AND (election_date >= current_date, or
         no date and election_year >= the current year). A past measure with no result
         is result_not_loaded, never upcoming. is_upcoming = (ballot_status = 'upcoming').
         source_scraped_at = when the NCSL export was scraped: the UTC stamp in the CSV
         file name, else bronze scraped_at (the load time, which can be months later).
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
        max(source_url)                                     as source_url,
        -- the export's own scrape time from its file name (ballot_measures_20260524T190605Z.csv), else the load time
        max(coalesce(
            to_timestamp(substring(source_csv_path from '(\d{8}T\d{6})Z'), 'YYYYMMDD"T"HH24MISS')::timestamp
                at time zone 'UTC',
            scraped_at
        ))                                                  as source_scraped_at
    from src
    group by state_code, election_year::integer, measure_title, coalesce(ballot_label, '')
),

final as (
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
    source_url::text                                        as source_url,
    source_scraped_at::timestamptz                          as source_scraped_at
from collapsed
)

select
    ballot_measure_result_id, state_code, state, election_year, election_date,
    measure_title, measure_summary, measure_type, ballot_label, ncsl_topics,
    passed, yes_share,
    (ballot_status = 'upcoming')                            as is_upcoming,
    source_url,
    ballot_status::text                                     as ballot_status,
    source_scraped_at
from (
    select
        final.*,
        case
            when passed is true  then 'passed'
            when passed is false then 'failed'
            when election_date is not null
                 then case when election_date >= current_date then 'upcoming' else 'result_not_loaded' end
            when election_year >= extract(year from current_date)::int then 'upcoming'
            else 'result_not_loaded'
        end                                                 as ballot_status
    from final
) s
