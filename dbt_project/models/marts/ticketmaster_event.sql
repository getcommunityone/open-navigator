{{
  config(
    materialized='table',
    tags=['marts', 'venue_event', 'ticketmaster']
  )
}}

/*
    Mart: ticketmaster_event (#4556): Ticketmaster events at our public venues, one row per event.
    PK  ticketmaster_event_id.
    FK  venue_id -> public_venue (null if the venue's match was later withdrawn; is_public_venue is then false and the
        event is not served).
    FK  jurisdiction_id -> jurisdictions.
    on_latest_read: the venue's latest read still listed it.
    is_add_on: a parking pass, VIP or premium package, suite or other add-on Ticketmaster sells as its own event.
    is_left_out_kind: anything but a show Ticketmaster files under Music, Sports, Arts & Theatre or Film, or anything
    religious, political or a fundraiser by any of its classifications or its title. The site lists no worship
    services, fundraisers or events for a candidate, party or ballot measure (AGENTS.md); Miscellaneous and unclassified
    listings (talks, dinners, expos) are where those sit, and so are Spoken Word, "An Evening with" and book tours,
    where candidates and pundits appear; when we can't tell we leave it out.
    Only events with is_public_venue and on_latest_read, and neither is_add_on nor is_left_out_kind, reach local_event.
*/

with matched as (
    select distinct on (ticketmaster_venue_id) ticketmaster_venue_id, venue_id
    from {{ ref('public_venue_ticketmaster') }}
    order by ticketmaster_venue_id, match_rule desc, venue_id
),

kinds as (
    select
        e.*,
        lower(concat_ws(' | ', e.classification_type, e.classification_sub_type)) as type_text,
        coalesce(e.classification_all, '') as all_text,
        lower(coalesce(e.classification_segment, '')) as segment_text,
        lower(e.name) as name_text
    from {{ ref('stg_ticketmaster_event') }} as e
)

select
    e.ticketmaster_event_id::text      as ticketmaster_event_id,
    e.name::text                       as name,
    e.event_url::text                  as event_url,
    e.local_date::date                 as local_date,
    e.local_time::text                 as local_time,
    e.date_tbd::boolean                as date_tbd,
    e.status_code::text                as status_code,
    e.classification_segment::text     as classification_segment,
    e.classification_genre::text       as classification_genre,
    e.classification_sub_genre::text   as classification_sub_genre,
    e.classification_type::text        as classification_type,
    e.classification_sub_type::text    as classification_sub_type,
    e.ticketmaster_venue_id::text      as ticketmaster_venue_id,
    p.venue_id::text                   as venue_id,
    p.venue_name::text                 as venue_name,
    p.jurisdiction_id::text            as jurisdiction_id,
    p.state_code::text                 as state_code,
    p.state::text                      as state,
    (p.venue_id is not null)::boolean  as is_public_venue,
    e.on_latest_read::boolean          as on_latest_read,
    (
        e.type_text ~ '(upsell|add-on|addon|parking|merchandise|vip|premium|package|suite|upgrade|voucher)'
        or e.name_text ~ '^\W*(parking|vip|premium|suite|upgrade|club access|hospitality|fast lane|early entry)\M'
        or e.name_text ~ '\m(parking pass|parking lot|vip packages?|vip experiences?|premium seating|suite rentals?|club seats?|parking passes|meet (and|&) greet)\M'
    )::boolean                         as is_add_on,
    (
        e.segment_text not in ('music', 'sports', 'arts & theatre', 'film')
        or e.all_text ~ '(religio|gospel|christian|worship|spiritual|church|faith|inspirational)'
        or e.all_text ~ '(fundrais|charity|political|politic|community/civic|lecture|seminar|spoken word)'
        or e.name_text ~ '\m(worship|revival|prayer|pray|church|ministr\w*|crusade|sermon|gospel|praise|bible|jesus|christ|easter|mass|service|faith|fundrais\w*|gala|benefit|banquet|dinner|luncheon|campaign|rally|candidate|election|ballot|vote|voters|pac|republicans?|democrats?|democratic|gop|party (dinner|banquet|fundraiser|convention)|for (congress|senate|governor|mayor|president|council|sheriff|judge|state house|state senate)|an evening with|in conversation|conversation with|book tour|town hall)\M'
    )::boolean                         as is_left_out_kind,
    e.fetched_at::timestamptz          as fetched_at
from kinds as e
left join matched as m on m.ticketmaster_venue_id = e.ticketmaster_venue_id
left join {{ ref('public_venue') }} as p on p.venue_id = m.venue_id
where e.name is not null
