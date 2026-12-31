-- #5848: rows that would give away a private location: a shelter that withholds it, or a nonprofit with a point or an address.
select n.nearby_place_id
from {{ ref('nearby_place') }} as n
left join {{ ref('homeless_resource') }} as h on n.kind in ('food', 'shelter') and h.resource_id = n.source_id
where h.location_withheld
   or (n.kind = 'nonprofit' and (n.latitude is not null or n.longitude is not null or n.detail is not null))
