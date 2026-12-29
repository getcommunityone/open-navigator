{{ config(severity='error', tags=['event-extraction', 'jurisdiction']) }}

/*
#5528: a point served by decision_place_label must be inside the decision's own government.

The address lookup can match the same street name in another town. The model keeps the label and drops such a point.
Passes when zero rows are returned.
*/

select pl.event_decision_id, pl.jurisdiction_id
from {{ ref('decision_place_label') }} as pl
inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = pl.jurisdiction_id
where {{ point_outside_jurisdiction('pl.latitude', 'pl.longitude', 'j.latitude', 'j.longitude', 'j.area_sq_miles') }}
