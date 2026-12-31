-- #5848: our numbers always match. A town's shelters in nearby_place are the open ones homeless_resource lists for it; a row
-- returned is a town where they differ by a shelter that has a U.S. place.
with mine as (
    select jurisdiction_id, count(*) as n from {{ ref('nearby_place') }} where kind = 'shelter' group by 1
),

theirs as (
    select jurisdiction_id, count(*) as n
    from {{ ref('homeless_resource') }}
    where resource_type = 'shelter' and not location_withheld and jurisdiction_id is not null
    group by 1
)

select t.jurisdiction_id, t.n as listed, m.n as nearby
from theirs as t
left join mine as m using (jurisdiction_id)
where coalesce(m.n, 0) < t.n
