-- #2877: every tracked special district has exactly one board, and no other district has one.
select coalesce(d.jurisdiction_id, b.jurisdiction_id) as jurisdiction_id
from (select jurisdiction_id from {{ ref('special_districts') }} where is_tracked) as d
full join {{ ref('special_district_governing_body') }} as b on b.jurisdiction_id = d.jurisdiction_id
where d.jurisdiction_id is null or b.jurisdiction_id is null
