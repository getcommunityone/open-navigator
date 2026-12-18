-- #4556 (owner, 2026-12-18): a Ticketmaster show is served only at a public venue, never at a business.
-- Fails on any served Ticketmaster row whose venue match is automatic but the venue has no known operator (named only
-- in meetings) or isn't a city or town venue, or whose listing is an add-on or a religious, fundraiser or political one.
select le.local_event_id, m.venue_id, m.match_rule
from {{ ref('local_event') }} as le
inner join {{ ref('ticketmaster_event') }} as t on md5('ticketmaster|' || t.ticketmaster_event_id) = le.local_event_id
inner join {{ ref('public_venue_ticketmaster') }} as m on m.ticketmaster_venue_id = t.ticketmaster_venue_id
inner join {{ ref('public_venue') }} as p on p.venue_id = m.venue_id
inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = p.jurisdiction_id
where le.host_kind = 'ticketmaster'
  and (
      (m.match_rule <> 'reviewed' and (p.operator is null or j.jurisdiction_type not in ('city', 'town')))
      or t.is_add_on
      or t.is_left_out_kind
  )

union all

-- And every automatic match, served or not, must meet the same bar.
select null, m.venue_id, m.match_rule
from {{ ref('public_venue_ticketmaster') }} as m
inner join {{ ref('public_venue') }} as p on p.venue_id = m.venue_id
inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = p.jurisdiction_id
where m.match_rule = 'name_and_place'
  and (p.operator is null or j.jurisdiction_type not in ('city', 'town'))
