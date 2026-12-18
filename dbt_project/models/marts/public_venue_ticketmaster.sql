{{
  config(
    materialized='table',
    tags=['marts', 'venue_event', 'ticketmaster']
  )
}}

/*
    Mart: public_venue_ticketmaster (#4556): which Ticketmaster venues are one of our public venues. One row per pair.
    Only these venues' events are ever asked for, so this table is the owner's rule (2026-12-18): Ticketmaster events
    are listed only at public venues, never at a business.

    A pair is matched when
      - a person listed it in public_venue_ticketmaster_seed (match_rule 'reviewed'), or
      - the public venue's confidence is high or medium, its name or one of its name variants equals the Ticketmaster
        venue's name (case, punctuation and a leading "The" ignored), the state is the same, and, for a city or town
        venue, so is the city (match_rule 'name_and_place').
    Low-confidence venues (names heard in meetings once) are matched only by review: a near-miss name could be a
    business.

    PK  public_venue_ticketmaster_id = md5(venue_id | ticketmaster_venue_id).
    FK  venue_id -> public_venue.
*/

with venue as (
    select
        v.venue_id, v.state_code, v.confidence, j.jurisdiction_type,
        {{ ticketmaster_name_key('j.name') }} as place_key,
        array_append(coalesce(v.name_variants, '{}'::text[]), v.venue_name) as names
    from {{ ref('public_venue') }} as v
    inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = v.jurisdiction_id
),

venue_name as (
    select venue_id, state_code, confidence, jurisdiction_type, place_key, {{ ticketmaster_name_key('n') }} as name_key
    from venue, unnest(names) as n
),

auto as (
    select distinct c.venue_id, c.ticketmaster_venue_id
    from {{ ref('stg_ticketmaster_venue') }} as c
    inner join venue_name as v
        on v.venue_id = c.venue_id
       and v.name_key = {{ ticketmaster_name_key('c.name') }}
       and v.state_code = c.state_code
    where v.confidence in ('high', 'medium')
      and (v.jurisdiction_type not in ('city', 'town') or v.place_key = {{ ticketmaster_name_key('c.city') }})
),

matched as (
    select venue_id, ticketmaster_venue_id, 'reviewed' as match_rule
    from {{ ref('public_venue_ticketmaster_seed') }}
    union all
    select a.venue_id, a.ticketmaster_venue_id, 'name_and_place'
    from auto as a
    where not exists (
        select 1 from {{ ref('public_venue_ticketmaster_seed') }} as s
        where s.venue_id = a.venue_id and s.ticketmaster_venue_id = a.ticketmaster_venue_id
    )
)

select
    md5(m.venue_id || '|' || m.ticketmaster_venue_id)::text as public_venue_ticketmaster_id,
    m.venue_id::text                                       as venue_id,
    m.ticketmaster_venue_id::text                          as ticketmaster_venue_id,
    m.match_rule::text                                     as match_rule
from matched as m
inner join {{ ref('public_venue') }} as p on p.venue_id = m.venue_id
