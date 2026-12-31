-- #5841: a home the site doesn't name by its block is in no block or block_group row of reel_area. Rows returned are clips that
-- give such a home away, unless another place of the same decision is in that block.
with latest as (
    select distinct on (event_decision_id) event_decision_id, analysis_id, primary_place_id, place_refs
    from {{ ref('event_decision') }}
    order by event_decision_id, extracted_at desc
),

homes as (
    select l.event_decision_id, h.block_geoid, h.area_name is distinct from h.tract_area_name as is_named
    from latest as l
    join {{ ref('event_place_home') }} as h on h.analysis_id = l.analysis_id
     and (h.place_id = l.primary_place_id or (jsonb_typeof(l.place_refs) = 'array' and l.place_refs ? h.place_id))
    where h.is_home and h.block_geoid is not null
)

select a.reel_id, a.level
from homes as u
join {{ ref('reel') }} as r on r.event_decision_id = u.event_decision_id
join {{ ref('reel_area') }} as a on a.reel_id = r.reel_id and a.level = 'block'
 and a.area_key = {{ reel_area_key('block', 'u.block_geoid') }}
where not u.is_named
  and not exists (
      select 1 from homes as n
      where n.event_decision_id = u.event_decision_id and n.block_geoid = u.block_geoid and n.is_named
  )
  and not exists (
      select 1 from {{ ref('meeting_place_tract') }} as m
      where m.event_decision_id = u.event_decision_id and not m.is_private_home and m.block_geoid = u.block_geoid
  )
