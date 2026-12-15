{{ config(severity='error', tags=['interestingness', 'jurisdiction']) }}

/*
#3472: the share of decisions with no government stays small.

A decision with no jurisdiction_id drops off place pages, maps and topic_money_and_talk.
Since the government is taken from the meeting first (int_civic__decision_place), the
local warehouse went from 62% unmatched (7,158 of 11,520) to 1.05% (132 of 12,532) on
2026-12-13. The rest are listed, by meeting, in decision_place_review.

Returns one row (fails) when more than `decision_jurisdiction_max_unmatched_share`
(default 0.05) of item_interestingness has a NULL jurisdiction_id, with the counts and
the share so the failure reports the figure. Passes on an empty table.
*/

{% set max_share = var('decision_jurisdiction_max_unmatched_share', 0.05) %}

with counts as (
    select
        count(*)                                        as decisions,
        count(*) filter (where jurisdiction_id is null) as unmatched
    from {{ ref('item_interestingness') }}
)

select
    decisions,
    unmatched,
    round(unmatched::numeric / decisions, 4) as unmatched_share,
    {{ max_share }}                          as max_share
from counts
where decisions > 0
  and unmatched::numeric / decisions > {{ max_share }}
