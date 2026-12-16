/*
    public.jurisdiction_office — a government's office: its city hall address, ZIP and office hours (#2748).

    GRAIN: one row per jurisdiction_id. Today the only source is the University of Tennessee MTAS city directory
    (stg_mtas__city), so every row is a Tennessee city or town. MTAS notes that it does not verify what municipalities
    send: the address and hours are shown as MTAS lists them, credited to MTAS.

    MATCH: an MTAS row is matched to a Tennessee city row of jurisdictions on the place-name key
    (normalize_jurisdiction_label_for_match, both sides) and state:
      1. one candidate                                       -> that one (match_basis = 'name');
      2. several, of which exactly one is a government       -> the government ('name_government');
      3. several, of which exactly one is in MTAS's county   -> that one ('name_county'), the county read from
                                                                jurisdiction_county_crosswalk.
    Anything still ambiguous, and every unmatched row, is left out, never guessed. A jurisdiction two MTAS rows match
    is left out too.

    PK : jurisdiction_id
    FK : jurisdiction_id -> jurisdictions
*/

with

mtas as (
    select * from {{ ref('stg_mtas__city') }}
    where name_key is not null
),

places as (
    select
        j.jurisdiction_id,
        j.state_code,
        coalesce(j.is_government, false)                                        as is_government,
        {{ normalize_jurisdiction_label_for_match('j.name') }}                  as name_key,
        {{ normalize_jurisdiction_label_for_match('cw.county_name') }}          as county_key
    from {{ ref('jurisdictions') }} j
    left join {{ ref('jurisdiction_county_crosswalk') }} cw on cw.geoid = j.geoid
    where j.state_code = 'TN'
      and j.jurisdiction_type = 'city'
),

candidates as (
    select
        m.city,
        p.jurisdiction_id,
        p.is_government,
        (m.county_key is not null and p.county_key = m.county_key)              as county_matches,
        count(*) over (partition by m.city)                                     as n_all,
        count(*) filter (where p.is_government) over (partition by m.city)      as n_gov,
        count(*) filter (where m.county_key is not null and p.county_key = m.county_key)
            over (partition by m.city)                                          as n_county
    from mtas m
    join places p on p.name_key = m.name_key and p.state_code = m.state_code
),

picked as (
    select
        city,
        jurisdiction_id,
        case
            when n_all = 1 then 'name'
            when n_gov = 1 and is_government then 'name_government'
            when n_gov <> 1 and n_county = 1 and county_matches then 'name_county'
        end                                                                     as match_basis
    from candidates
),

matched as (
    select
        city,
        jurisdiction_id,
        match_basis,
        count(*) over (partition by jurisdiction_id)                            as n_rows_for_jurisdiction
    from picked
    where match_basis is not null
)

select
    x.jurisdiction_id::text                                 as jurisdiction_id,
    m.state_code::text                                      as state_code,
    m.state::text                                           as state,
    m.address::text                                         as office_address,
    m.zip::text                                             as office_zip,
    m.office_hours::text                                    as office_hours,
    'mtas'::text                                            as source,
    m.source_url::text                                      as source_url,
    m.fetched_at::timestamptz                               as source_fetched_at,
    m.city::text                                            as source_name,
    x.match_basis::text                                     as match_basis
from matched x
join mtas m on m.city = x.city
where x.n_rows_for_jurisdiction = 1
