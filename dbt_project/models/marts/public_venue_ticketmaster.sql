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
      - the public venue has evidence that a government runs it (a known operator: curated in public_venue_seed or
        listed on the city's own facility pages), it belongs to a city or town, its name or one of its name variants
        equals the Ticketmaster venue's name (case, punctuation and a leading "The" ignored), and the state and city
        are the same (match_rule 'name_and_place'), and no other public venue matches that Ticketmaster venue.
    A venue named only in meetings has no operator: its confidence says the place exists, not who runs it, and some
    are businesses (a racetrack, a hotel, a comedy club). County venues have no city to check. Both are matched only
    by review. A Ticketmaster venue a person reviewed is never also matched automatically.

    PK  public_venue_ticketmaster_id = md5(venue_id | ticketmaster_venue_id).
    FK  venue_id -> public_venue.
*/

with venue as (
    select
        v.venue_id, v.state_code, v.operator, j.jurisdiction_type,
        {{ ticketmaster_name_key('j.name') }} as place_key,
        array_append(coalesce(v.name_variants, '{}'::text[]), v.venue_name) as names
    from {{ ref('public_venue') }} as v
    inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = v.jurisdiction_id
),

venue_name as (
    select venue_id, state_code, operator, jurisdiction_type, place_key, {{ ticketmaster_name_key('n') }} as name_key
    from venue, unnest(names) as n
),

auto_candidate as (
    select distinct c.venue_id, c.ticketmaster_venue_id
    from {{ ref('stg_ticketmaster_venue') }} as c
    inner join venue_name as v
        on v.venue_id = c.venue_id
       and v.name_key = {{ ticketmaster_name_key('c.name') }}
       and v.state_code = c.state_code
    where v.operator is not null
      and v.jurisdiction_type in ('city', 'town')
      and v.place_key = {{ ticketmaster_name_key('c.city') }}
),

-- One Ticketmaster venue matching two public venues is ambiguous: leave it for a person.
auto as (
    select venue_id, ticketmaster_venue_id
    from auto_candidate as a
    where (select count(*) from auto_candidate as b where b.ticketmaster_venue_id = a.ticketmaster_venue_id) = 1
),

matched as (
    select venue_id, ticketmaster_venue_id, 'reviewed' as match_rule
    from {{ ref('public_venue_ticketmaster_seed') }}
    union all
    select a.venue_id, a.ticketmaster_venue_id, 'name_and_place'
    from auto as a
    where not exists (
        select 1 from {{ ref('public_venue_ticketmaster_seed') }} as s
        where s.ticketmaster_venue_id = a.ticketmaster_venue_id
    )
)

select
    md5(m.venue_id || '|' || m.ticketmaster_venue_id)::text as public_venue_ticketmaster_id,
    m.venue_id::text                                       as venue_id,
    m.ticketmaster_venue_id::text                          as ticketmaster_venue_id,
    m.match_rule::text                                     as match_rule
from matched as m
inner join {{ ref('public_venue') }} as p on p.venue_id = m.venue_id
