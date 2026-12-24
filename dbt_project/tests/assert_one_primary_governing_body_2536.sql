-- #2536: every county, city, town and school district that is a government has exactly one primary body, and no local
-- place has two. (A state has two: its chambers.) Returns the places that break this.
select
    j.jurisdiction_id,
    j.name,
    j.jurisdiction_type,
    count(*) filter (where g.is_primary) as primary_bodies
from {{ ref('jurisdictions') }} as j
left join {{ ref('governing_body') }} as g on g.jurisdiction_id = j.jurisdiction_id
where j.jurisdiction_type in ('county', 'city', 'town', 'school_district')
group by j.jurisdiction_id, j.name, j.jurisdiction_type, j.is_government, j.funcstat
having count(*) filter (where g.is_primary) > 1
    or (count(*) filter (where g.is_primary) = 0
        and case when j.jurisdiction_type = 'school_district' then j.funcstat is distinct from 'F' else j.is_government end)
