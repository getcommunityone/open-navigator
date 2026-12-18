-- #4556 (owner, 2026-12-18): a Ticketmaster show is served only at a public venue a government runs, never at a
-- business. Fails on any served Ticketmaster row whose venue was not reviewed in public_venue_ticketmaster_seed, or
-- whose listing is an add-on or a kind the site leaves out.
select le.local_event_id
from {{ ref('local_event') }} as le
inner join {{ ref('ticketmaster_event') }} as t on md5('ticketmaster|' || t.ticketmaster_event_id) = le.local_event_id
where le.host_kind = 'ticketmaster'
  and (
      t.is_add_on
      or t.is_left_out_kind
      or not exists (
          select 1 from {{ ref('public_venue_ticketmaster_seed') }} as s
          where s.ticketmaster_venue_id = t.ticketmaster_venue_id and s.venue_id = t.venue_id
      )
  )

union all

-- A Ticketmaster row whose local_event_id matches nothing in ticketmaster_event is unexplained.
select le.local_event_id
from {{ ref('local_event') }} as le
where le.host_kind = 'ticketmaster'
  and not exists (
      select 1 from {{ ref('ticketmaster_event') }} as t
      where md5('ticketmaster|' || t.ticketmaster_event_id) = le.local_event_id
  )
