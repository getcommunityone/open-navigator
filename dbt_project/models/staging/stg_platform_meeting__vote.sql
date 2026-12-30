{{ config(materialized='view', tags=['staging', 'meetings', 'platform_meetings', 'roll_call']) }}

/*
staging.stg_platform_meeting__vote (#5632): each member's vote as Legistar publishes it. Grain: one row per
(platform_meeting_id, event_item_id, position in the item's list of votes).

vote is the member's own recorded word, in the five words ingestion.meetings.roll_call uses. Null for a word that is no
vote: a non-voting member, "Did Not Vote", a voice vote, "Present", or a blank.

SOURCE: bronze.bronze_platform_meeting.votes_json (scrapers.platforms.legistar).
*/
select
    md5(m.platform || '|' || m.meeting_uid)                         as platform_meeting_id,
    i.item ->> 'event_item_id'                                      as event_item_id,
    v.position::integer                                             as position,
    nullif(btrim(regexp_replace(i.item ->> 'title', '\s+', ' ', 'g')), '')          as item_title,
    nullif(btrim(regexp_replace(i.item ->> 'action_name', '\s+', ' ', 'g')), '')    as action,
    lower(nullif(btrim(i.item ->> 'passed_flag_name'), ''))         as passed_flag,
    nullif(btrim(regexp_replace(v.vote ->> 'person_name', '\s+', ' ', 'g')), '')    as official_name,
    case
        when w.word in ('aye', 'ayes', 'yes', 'yea', 'yeas', 'yeah', 'for', 'in favor', 'voting aye') then 'yes'
        when w.word in ('nay', 'nays', 'nayes', 'no', 'noes', 'against', 'opposed', 'voting nay') then 'no'
        when w.word in ('abstain', 'abstained') then 'abstain'
        when w.word in ('recused', 'recuse') then 'recused'
        when w.word in ('absent', 'excused', 'away', 'not present', 'out-chamber', 'out of room') then 'absent'
    end                                                             as vote
from {{ source('bronze', 'bronze_platform_meeting') }} as m
cross join lateral jsonb_array_elements(case when jsonb_typeof(m.votes_json) = 'array' then m.votes_json end) as i(item)
cross join lateral jsonb_array_elements(
    case when jsonb_typeof(i.item -> 'votes') = 'array' then i.item -> 'votes' end
) with ordinality as v(vote, position)
cross join lateral (select lower(btrim(v.vote ->> 'value_name')) as word) as w
where nullif(i.item ->> 'event_item_id', '') is not null
