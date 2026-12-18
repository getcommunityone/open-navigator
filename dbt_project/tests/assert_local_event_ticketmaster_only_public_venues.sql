-- #4556 (owner, 2026-12-18): a Ticketmaster event is served only at one of our public venues, never at a business.
-- Every local_event row from Ticketmaster must come from a ticketmaster_event matched to a public venue.
select le.local_event_id
from {{ ref('local_event') }} as le
where le.host_kind = 'ticketmaster'
  and not exists (
      select 1
      from {{ ref('ticketmaster_event') }} as t
      inner join {{ ref('public_venue_ticketmaster') }} as m on m.ticketmaster_venue_id = t.ticketmaster_venue_id
      where md5('ticketmaster|' || t.ticketmaster_event_id) = le.local_event_id
        and t.is_public_venue and t.on_latest_read
  )
