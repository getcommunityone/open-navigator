-- #5848: rows that would give away a private location: a shelter that withholds it, under any kind, or a nonprofit with a point,
-- an address or a neighborhood.
select n.nearby_place_id
from {{ ref('nearby_place') }} as n
join {{ ref('homeless_resource') }} as h on n.kind in ('food', 'shelter') and h.resource_id = n.source_id
where h.location_withheld

union all
select n.nearby_place_id
from {{ ref('nearby_place') }} as n
where n.kind = 'nonprofit'
  and (n.latitude is not null or n.longitude is not null or n.detail is not null or n.block_group_geoid is not null)

union all
select n.nearby_place_id
from {{ ref('nearby_place') }} as n
join {{ source('bronze', 'bronze_organizations_nonprofits_irs') }} as o on n.kind = 'nonprofit' and o.ein = n.source_id
join {{ ref('homeless_resource') }} as h
    on h.location_withheld and h.state_code = upper(o.state_code) and lower(btrim(h.city)) = lower(btrim(o.city))
    and {{ normalize_org_name('h.name') }} = {{ normalize_org_name('o.name') }}
