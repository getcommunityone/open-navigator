-- A past mayor is never shown beside the current one (#5943): among a city's or town's current officials, every row
-- titled "Mayor" from Open States, CivicPatch, the Conference of Mayors or the government's own page has one last name.
-- Three Texas names belong to two cities each (Clarksville and Clarksville City, two Lakesides, two Renos), so the Texas
-- Municipal League rightly lists two mayors.
select
    state_code,
    {{ city_match_key("regexp_replace(jurisdiction, '\\s+government$', '', 'gi')") }} as name_key,
    string_agg(distinct full_name || ' (' || split_part(id, ':', 1) || ')', ', ') as mayors
from {{ ref('contact_official') }}
where office = 'government'
  and is_current
  and title ~* '^mayor(,.*)?$'
group by 1, 2
having count(distinct {{ last_name_key('full_name') }}) > 1
   and not (state_code = 'TX' and bool_and(id like 'tml:%')
            and {{ city_match_key("regexp_replace(jurisdiction, '\\s+government$', '', 'gi')") }} in ('clarksville', 'lakeside', 'reno'))
