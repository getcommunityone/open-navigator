{{
  config(
    materialized='table',
    tags=['marts', 'venue_event', 'ticketmaster']
  )
}}

/*
    Mart: public_venue_ticketmaster (#4556): which Ticketmaster venues are one of our public venues. One row per
    Ticketmaster venue. Only these venues' events are ever asked for, so this table is the owner's rule (2026-12-18):
    Ticketmaster events are listed only at public venues a government runs, never at a business.

    Every row is reviewed by a person (public_venue_ticketmaster_seed): they check that a government runs the venue and
    that the Ticketmaster venue is the same building (address), and say how in the note. Nothing is matched by name
    alone: a city's room list holds generic names ("Chapel", "Chamber", "Main Arena") that a business in the same town
    can share, and a place named in meetings may be a business. `python -m ingestion.ticketmaster.discovery candidates`
    lists what the venue search found, for the reviewer.

    PK  public_venue_ticketmaster_id = md5(venue_id | ticketmaster_venue_id). ticketmaster_venue_id is unique.
    FK  venue_id -> public_venue.
*/

select
    md5(s.venue_id || '|' || s.ticketmaster_venue_id)::text as public_venue_ticketmaster_id,
    s.venue_id::text                                       as venue_id,
    s.ticketmaster_venue_id::text                          as ticketmaster_venue_id,
    'reviewed'::text                                       as match_rule
from {{ ref('public_venue_ticketmaster_seed') }} as s
inner join {{ ref('public_venue') }} as p on p.venue_id = s.venue_id
