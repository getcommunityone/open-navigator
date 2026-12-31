-- An Open States official whose term is over is current only when it is a mayor another source still names (#5943).
select c.id, c.title, s.end_date
from {{ ref('contact_official') }} as c
join {{ ref('stg_openstates__official') }} as s on s.ocd_membership_id = c.id
left join {{ ref('official_contact_override') }} as o
    on lower(trim(o.full_name)) = lower(trim(c.full_name)) and o.state_code = c.state_code
where c.is_current
  and s.end_date < current_date
  and o.full_name is null
  and not {{ is_mayor_title('c.title') }}
