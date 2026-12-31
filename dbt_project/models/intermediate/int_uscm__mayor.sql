{{ config(materialized='view') }}

/*
    Mayors on the U.S. Conference of Mayors' list (#5906) with the government they lead.

    GRAIN: one row per jurisdiction_id. Two rules keep a wrong mayor off the site:

    - a mayor whose next election date is not in the future is left out: the vote may have changed the mayor since the
      list was read. So is one with no date.
    - a name matches a place only when exactly one city or town in the state has it, and only one row of the list does.
*/

with place as (
    select
        jurisdiction_id,
        name,
        state_code,
        state_name,
        website_url,
        {{ normalize_jurisdiction_label_for_match('name') }} as name_key,
        count(*) over (partition by state_code, {{ normalize_jurisdiction_label_for_match('name') }}) as same_name_places
    from {{ ref('jurisdictions') }}
    where is_government
      and jurisdiction_type in ('city', 'town')
),

mayor as (
    select
        *,
        {{ normalize_jurisdiction_label_for_match('municipality_name') }} as name_key,
        count(*) over (partition by state_code, {{ normalize_jurisdiction_label_for_match('municipality_name') }}) as same_name_rows
    from {{ ref('stg_uscm__mayor') }}
)

select
    m.uscm_mayor_id,
    p.jurisdiction_id,
    m.full_name,
    'Mayor'::text                                   as title,
    p.name                                          as jurisdiction_name,
    p.state_code,
    p.state_name                                    as state,
    p.website_url,
    m.next_election_date,
    m.source_url,
    m.read_at
from mayor as m
join place as p on p.state_code = m.state_code and p.name_key = m.name_key
where p.same_name_places = 1
  and m.same_name_rows = 1
  and m.next_election_date > current_date
