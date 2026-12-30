{{ config(materialized='table', tags=['intermediate', 'meetings', 'platform_meetings', 'roll_call']) }}

/*
int_platform_meeting__roll_call (#5632): one vote per member of a body on each Legistar item. GRAIN: one row per
(platform_meeting_id, event_item_id, official_name).

A member listed twice with the same vote counts once. A member listed with two different votes is left out: the record
contradicts itself, so neither is shown (as in ingestion.meetings.roll_call). A word that is no vote is left out too.
*/
select
    platform_meeting_id,
    event_item_id,
    official_name,
    min(vote)                                               as vote,
    min(position)::integer                                  as position
from {{ ref('stg_platform_meeting__vote') }}
where official_name ~ '[[:alpha:]]{2}'
  and vote is not null
group by 1, 2, 3
having count(distinct vote) = 1
