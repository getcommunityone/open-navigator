{{ config(severity='warn') }}

/*
#2554: a town official shows the town's website, not that of a school district with the same name. A row is a local
official whose website belongs, in jurisdictions, only to a school district of the state.
*/

select c.id, c.jurisdiction, c.state_code, c.website_url
from {{ ref('contact_official') }} as c
where c.office in ('government', 'executive')
  and exists (
      select 1 from {{ ref('jurisdictions') }} as s
      where s.state_code = c.state_code
        and s.website_url = c.website_url
        and s.jurisdiction_type = 'school_district'
  )
  and not exists (
      select 1 from {{ ref('jurisdictions') }} as t
      where t.state_code = c.state_code
        and t.website_url = c.website_url
        and t.jurisdiction_type <> 'school_district'
  )
