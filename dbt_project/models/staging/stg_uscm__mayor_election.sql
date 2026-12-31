{{ config(materialized='view') }}

/*
    Staging: mayoral elections from archive.org's copy of the U.S. Conference of Mayors' results page (#5913).

    Source: bronze.bronze_uscm_mayor_election (scrapers.uscm.election_winners).

    GRAIN: one row per state, city and election date. The page's last column holds either the winner's name or a note
    ("Runoff: A vs. B"). winner_name is null for a note, so no one is ever called a winner who isn't.
*/

with result as (
    select
        *,
        btrim(regexp_replace(winner_raw, '^\s*mayor\s+', '', 'i')) as winner
    from {{ source('bronze', 'bronze_uscm_mayor_election') }}
)

select
    'uscm_election:' || md5(state_code || '|' || lower(btrim(municipality_name)) || '|' || election_date::text) as uscm_election_id,
    state_code::text                                as state_code,
    btrim(municipality_name)::text                  as municipality_name,
    election_date::date                             as election_date,
    nullif(btrim(current_mayor_raw), '')::text      as mayor_before,
    case
        when winner ~ '^[[:upper:]]\S*(\s+\S+){1,5}$'
         and winner !~ '[0-9:;/?*]'
         and winner !~* '\y(run-?off|vs|versus|tbd|undecided|pending|recount|appoint(ed|ment)?|council|term|vacant|resigned|election|interim|acting|leads?|leading|too close|and|or)\y'
        then winner
    end::text                                       as winner_name,
    source_url::text                                as source_url,
    copied_at::timestamptz                          as copied_at
from result
