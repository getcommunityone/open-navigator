{{ config(severity='error', tags=['interestingness', 'jurisdiction']) }}

/*
#5337: every scored decision in item_interestingness must have a row in int_civic__decision_place.

When int_civic__decision_place is stale after newly analysed decisions arrive, item_interestingness rows lose
their government (jurisdiction_id is NULL) and drop out of the weekly edition and email counts.
Passes when zero rows are returned.
*/

select ii.event_decision_id
from {{ ref('item_interestingness') }} ii
left join {{ ref('int_civic__decision_place') }} dp
  on dp.event_decision_id = ii.event_decision_id
where dp.event_decision_id is null
