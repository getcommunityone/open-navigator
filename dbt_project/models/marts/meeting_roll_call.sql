/*
public.meeting_roll_call (#5632, #3299): how each official voted, where the record names them.

GRAIN: one row per vote and official. PK (roll_call_item_id, official_name). FK roll_call_item_id -> meeting_roll_call_item.
official_name is printed as the record prints it; the same person can be written two ways by two governments, and no row
says two names are one person. position keeps the record's own order.

SOURCE: int_platform_meeting__roll_call (Legistar), bronze.bronze_meeting_roll_call (clerk's records).
*/
with

votes as (
    select
        md5('legistar|' || platform_meeting_id || '|' || event_item_id) as roll_call_item_id,
        official_name,
        vote,
        position
    from {{ ref('int_platform_meeting__roll_call') }}

    union all

    select
        i.roll_call_item_id,
        v.official_name,
        v.vote,
        row_number() over (partition by i.roll_call_item_id order by v.official_name)::integer
    from {{ source('bronze', 'bronze_meeting_roll_call') }} as v
    inner join {{ ref('stg_meeting_roll_call__item') }} as i
        on i.meeting_key = v.meeting_key
       and i.item_key = v.item_key
       and i.names_known
)

select
    v.roll_call_item_id::text                               as roll_call_item_id,
    v.official_name::text                                   as official_name,
    v.vote::text                                            as vote,
    v.position::integer                                     as position
from votes as v
inner join {{ ref('meeting_roll_call_item') }} as i
    on i.roll_call_item_id = v.roll_call_item_id
