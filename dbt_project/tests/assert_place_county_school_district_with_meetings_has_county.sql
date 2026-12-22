{{ config(severity='error', tags=['editions']) }}

/*
    Every school district with recorded meetings is linked to at least one county in place_county (#3513), so its
    meetings reach a county's weekly-edition roll-up. Returns each such district with no county.

    Fails on any. Before the NCES relationship file, 37 districts had no county (10,893 districts locally,
    2026-12-13); with the GRF23 file loaded (2026-12-18), 13,209 of 13,628 districts have one and every district with
    recorded meetings does, so the bound is 0.
*/

select distinct j.jurisdiction_id, j.name, j.state_code
from {{ ref('recorded_meeting_year') }} as r
inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = r.jurisdiction_id
where j.jurisdiction_type = 'school_district'
  and not exists (select 1 from {{ ref('place_county') }} as pc where pc.jurisdiction_id = j.jurisdiction_id)
