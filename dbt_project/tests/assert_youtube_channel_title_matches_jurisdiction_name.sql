{{ config(severity='warn', tags=['youtube', 'junk-gate']) }}
-- #1771: lists YouTube channels whose mapped jurisdiction's name appears in the channel title
-- only inside a longer phrase ("National Council on U.S.-Arab Relations" mapped to Arab, AL),
-- so the next name collision is found before it is served.
--
-- A title is a candidate when, after removing the jurisdiction name (minus a leading "City of" etc.),
-- its state name, and generic government words, other words remain. The name must appear as whole
-- words, so a name buried inside another word is not matched at all. Titles such as
-- "City of Calera, Alabama" pass.
-- Channels already gated by int_youtube_gated_channel are left out: their verdict is recorded
-- (the Arab channel in #1771 is found by this rule until its verdict is written).
-- A review list, not a gate: warn severity. Returns the candidates; a clean run is 0 rows.

with filed as (
    -- where each channel's videos are filed, read before the gate so gated channels show too
    select distinct
        nullif(trim(channel_id), '') as channel_id,
        nullif(trim(jurisdiction_name), '') as jurisdiction_name,
        nullif(trim(state_code), '') as state_code
    from {{ source('bronze', 'bronze_event_youtube') }}
    where nullif(trim(jurisdiction_name), '') is not null
),

states as (
    select distinct state_code, state_name
    from {{ ref('jurisdictions') }}
    where state_name is not null
),

mapped as (
    select
        b.channel_id,
        b.channel_title,
        f.jurisdiction_name,
        f.state_code,
        s.state_name
    from {{ source('bronze', 'bronze_events_channels') }} b
    inner join filed f
        on f.channel_id = b.channel_id
    left join states s
        on s.state_code = f.state_code
    where nullif(trim(b.channel_title), '') is not null
      and length(f.jurisdiction_name) >= 3
),

normalized as (
    select
        *,
        ' ' || lower(trim(regexp_replace(channel_title, '[^A-Za-z0-9]+', ' ', 'g'))) || ' ' as t,
        ' ' || lower(trim(regexp_replace(
            regexp_replace(jurisdiction_name, '^(city|town|village|borough|township) of ', '', 'i'),
            '[^A-Za-z0-9]+', ' ', 'g'))) || ' ' as nm,
        ' ' || lower(coalesce(state_name, '')) || ' ' as st
    from mapped
),

residue as (
    select
        *,
        trim(regexp_replace(
            replace(replace(t, nm, ' '), st, ' '),
            '\m(city|town|village|county|parish|township|borough|of|the|and|government|govt|tv|channel|meetings|meeting|live|official|council|board|commission|commissioners|commissioner|court|school|schools|district|public|access|media|video|videos|youtube|state|television|community|municipal|communications|online|streaming|[a-z]{2})\M',
            ' ', 'g')) as left_over
    from normalized
)

select
    r.channel_id,
    r.channel_title,
    r.jurisdiction_name,
    r.state_code,
    r.left_over
from residue r
where position(r.nm in r.t) > 0
  and r.left_over <> ''
  and r.channel_id not in (select channel_id from {{ ref('int_youtube_gated_channel') }})
