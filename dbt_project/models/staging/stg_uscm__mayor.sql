{{ config(materialized='view') }}

/*
    Staging: mayors on the U.S. Conference of Mayors' "Meet the Mayors" list (#5906).

    Source: bronze.bronze_jurisdictions_municipalities_uscm (scrapers.uscm, ingestion.uscm.mayors), the newest reading only:
    a city that has left the list is not carried.

    GRAIN: one row per state and city. The list gives each city's next election, so a mayor whose election has come can be
    told from one still in office. The list's phones, emails and photos are not used here.
*/

with listed as (
    select
        *,
        max(scraped_at) over () as last_read_at
    from {{ source('bronze', 'bronze_jurisdictions_municipalities_uscm') }}
)

select
    'uscm:' || md5(upper(btrim(state_code)) || '|' || lower(btrim(municipality_name))) as uscm_mayor_id,
    upper(btrim(state_code))::text                  as state_code,
    btrim(municipality_name)::text                  as municipality_name,
    btrim(mayor_name)::text                         as full_name,
    case
        when next_election_raw ~ '^\s*\d{1,2}/\d{1,2}/\d{4}\s*$' then to_date(btrim(next_election_raw), 'MM/DD/YYYY')
    end::date                                       as next_election_date,
    btrim(source_url)::text                         as source_url,
    scraped_at::timestamptz                         as read_at
from listed
where scraped_at >= last_read_at - interval '1 day'
  and nullif(btrim(mayor_name), '') is not null
  and mayor_name !~* '\y(vacant|vacancy|tbd|unknown|acting|interim)\y'
