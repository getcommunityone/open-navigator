{{ config(severity='error') }}

/*
#2554: every named Alabama county officeholder is served once in contact_official, under a county we list.
Output: one row per failed check.
*/

select 'missing_or_repeated:' || o.office_id as check_name
from {{ ref('stg_al_sos__office') }} as o
left join {{ ref('contact_official') }} as c on c.id = 'al_sos:' || o.office_id
group by o.office_id
having count(c.id) <> 1

union all

select 'unknown_county:' || o.county as check_name
from {{ ref('stg_al_sos__office') }} as o
where not exists (
    select 1
    from {{ ref('jurisdictions') }} as j
    where j.state_code = 'AL'
      and j.jurisdiction_type = 'county'
      and lower(j.name) = lower(o.jurisdiction_name)
)
