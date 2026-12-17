-- #2897: one row per facility and link_kind (a facility is its ccn, else its name in its jurisdiction).
select coalesce(ccn, facility_name || '|' || jurisdiction_id) as facility, link_kind, count(*) as n
from {{ ref('facility_care_link') }}
group by 1, 2
having count(*) > 1
