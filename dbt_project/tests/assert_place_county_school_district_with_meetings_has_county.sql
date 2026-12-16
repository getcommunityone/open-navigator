{{ config(severity='error', warn_if='>0', error_if='>37', tags=['editions']) }}

/*
    Every school district with recorded meetings is linked to at least one county in place_county (#3513), so its
    meetings reach a county's weekly-edition roll-up. Returns each such district with no county.

    Warns on any; fails past 37, the number of districts with no county before the NCES relationship file was used
    (10,893 districts locally, 2026-12-13), so coverage can only get better. Lower the bound once the file is loaded.
*/

select distinct j.jurisdiction_id, j.name, j.state_code
from {{ ref('recorded_meeting_year') }} as r
inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = r.jurisdiction_id
where j.jurisdiction_type = 'school_district'
  and not exists (select 1 from {{ ref('place_county') }} as pc where pc.jurisdiction_id = j.jurisdiction_id)
