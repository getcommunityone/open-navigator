-- A mayor from the U.S. Conference of Mayors' list (#5906) only fills a gap: the place has no other mayor, and never two
-- from the list.
with mayor as (
    select
        id,
        state_code,
        {{ normalize_jurisdiction_label_for_match("regexp_replace(jurisdiction, '\\s+government$', '', 'gi')") }} as name_key
    from {{ ref('contact_official') }}
    where office = 'government'
      and is_current is not false
      and {{ is_mayor_title('title') }}
)

select u.id, o.id as other_id
from mayor as u
join mayor as o on o.state_code = u.state_code and o.name_key = u.name_key and o.id <> u.id
where u.id like 'uscm:%'
