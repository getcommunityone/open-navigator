{{ config(materialized='table', tags=['intermediate', 'internet_archive'], indexes=[{'columns': ['identifier'], 'unique': true}],
          post_hook="analyze {{ this }}") }}

/*
    int_internet_archive__meeting_title (#5699): the archive.org items whose title is a government meeting's, with the state their tags
    name and the words of the title. Read by int_internet_archive__meeting_place, which gives them their government.

    GRAIN: one row per archive.org identifier. PK identifier. state_code is null when the tags name no state, or two.

    Left out: school and youth meetings (minors), candidate events (we take no side), shows and ceremonies, state legislatures, and
    Open Publica's own uploads, which come from Open Publica (#2190).
*/

with items as (
    select m.identifier, btrim(m.creator) as creator, m.channel_prefix, m.title, i.subjects, 'Government Access TV' = any(i.subjects) as is_own_channel
    from {{ ref('stg_bronze_internet_archive_item') }} as m
    join {{ source('bronze', 'bronze_internet_archive_item') }} as i on i.identifier = m.identifier
    where nullif(btrim(m.creator), '') is not null and m.creator <> 'OpenPublica'
      and m.title ~* '\m(council|committee|commission|commissioners|board|authority|hearing|briefing|select\s?board|selectmen|aldermen|trustees|town meeting)\M'
      and m.title !~* '\m(school|schools|education|student|students|youth|teen|teens|kids|children|university|college|candidate|candidates|debate|league of women|swearing|inauguration|ceremony|theater|theatre|concert|parade|festival|awards|graduation|worship|senate|house of representatives|house committee|conference committee|legislature|legislative|assembly)\M'
),

state_names as (
    select lower(state_name) as name, state_code from {{ ref('jurisdictions') }} where jurisdiction_type = 'state'
    union select lower(state_code), state_code from {{ ref('jurisdictions') }} where jurisdiction_type = 'state' and state_code not in ('IN', 'OR', 'ME', 'OK', 'HI')
),

item_state as (
    select i.identifier, min(s.state_code) as state_code
    from items as i cross join lateral unnest(i.subjects) as t (tag)
    join state_names as s on s.name = lower(btrim(t.tag))
    group by i.identifier
    having count(distinct s.state_code) = 1
)

select i.identifier::text as identifier, i.creator::text as creator, i.channel_prefix::text as channel_prefix, i.title::text as title,
       i.subjects::text[] as subjects, coalesce(i.is_own_channel, false)::boolean as is_own_channel, s.state_code::text as state_code,
       regexp_split_to_array(btrim(regexp_replace(i.title, '[^[:alnum:].''’&-]+', ' ', 'g')), ' ')::text[] as words
from items as i
left join item_state as s on s.identifier = i.identifier
