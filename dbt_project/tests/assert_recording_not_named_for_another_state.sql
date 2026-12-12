{{ config(severity='error', tags=['data_centers', 'youtube', 'jurisdictions']) }}

/*
#3008: recordings of other governments were filed under Alabama places (Jackson County, Michigan under Jackson County,
Alabama; Montgomery County, Indiana; Douglas County, Georgia; Coffee County, Tennessee; Tennessee Valley Authority board
meetings under Scottsboro). The reviewed fixes live in the seed youtube_channel_attribution_override.

This test fails when a served data center recording, filed under a state in var other_state_check_states, has captions
that name another state far more often than the filed state. It is the unit builder's rule (#3006, #3025,
reading_units.other_state, video part): another state named at least 3 times and at least 3 times as often as the
filed state (counted as 1 when it is never named). "West Virginia" is matched as its own name, so it never counts as
Virginia. A word boundary keeps Kansas from matching inside Arkansas.

The check runs only on states whose recordings have been reviewed against it (Alabama, 2026-12-12). Elsewhere the rule
still flags places named after another state (Delaware County, Indiana; Kansas City, Missouri), so a new state is added
only after its flags are reviewed (#3329). Fix a failure with a reviewed seed row, not by widening the rule.

Output: one row per flagged recording.
*/

{%- set check_states = var('other_state_check_states', ['AL']) %}

with

state_name (state_code, name) as (
    values
        ('AL', 'alabama'), ('AK', 'alaska'), ('AZ', 'arizona'), ('AR', 'arkansas'), ('CA', 'california'),
        ('CO', 'colorado'), ('CT', 'connecticut'), ('DE', 'delaware'), ('FL', 'florida'), ('GA', 'georgia'),
        ('HI', 'hawaii'), ('ID', 'idaho'), ('IL', 'illinois'), ('IN', 'indiana'), ('IA', 'iowa'), ('KS', 'kansas'),
        ('KY', 'kentucky'), ('LA', 'louisiana'), ('ME', 'maine'), ('MD', 'maryland'), ('MA', 'massachusetts'),
        ('MI', 'michigan'), ('MN', 'minnesota'), ('MS', 'mississippi'), ('MO', 'missouri'), ('MT', 'montana'),
        ('NE', 'nebraska'), ('NV', 'nevada'), ('NH', 'new hampshire'), ('NJ', 'new jersey'), ('NM', 'new mexico'),
        ('NY', 'new york'), ('NC', 'north carolina'), ('ND', 'north dakota'), ('OH', 'ohio'), ('OK', 'oklahoma'),
        ('OR', 'oregon'), ('PA', 'pennsylvania'), ('RI', 'rhode island'), ('SC', 'south carolina'),
        ('SD', 'south dakota'), ('TN', 'tennessee'), ('TX', 'texas'), ('UT', 'utah'), ('VT', 'vermont'),
        ('VA', 'virginia'), ('WV', 'west virginia'), ('WI', 'wisconsin'), ('WY', 'wyoming')
),

served as (
    select video_id, state_code from {{ ref('data_center_meeting_mention') }}
    union
    select video_id, state_code from {{ ref('data_center_comment') }}
),

checked as (
    select distinct video_id, state_code as filed_state
    from served
    where state_code in ({% for s in check_states %}'{{ s }}'{% if not loop.last %}, {% endif %}{% endfor %})
),

hits as (
    select c.video_id, c.filed_state, s.state_code, count(*) as n
    from checked as c
    inner join {{ source('bronze', 'bronze_event_youtube_transcript') }} as t on t.video_id = c.video_id
    cross join lateral regexp_matches(
        t.raw_text,
        '\m(west virginia|alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia'
        || '|hawaii|idaho|illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan'
        || '|minnesota|mississippi|missouri|montana|nebraska|nevada|new hampshire|new jersey|new mexico|new york'
        || '|north carolina|north dakota|ohio|oklahoma|oregon|pennsylvania|rhode island|south carolina|south dakota'
        || '|tennessee|texas|utah|vermont|virginia|wisconsin|wyoming)\M',
        'gi'
    ) as m
    inner join state_name as s on s.name = lower(m[1])
    where t.raw_text is not null
    group by 1, 2, 3
),

per_video as (
    select
        video_id,
        filed_state,
        coalesce(max(n) filter (where state_code = filed_state), 0)                       as filed_state_mentions,
        (array_agg(state_code order by n desc, state_code) filter (where state_code <> filed_state))[1]
                                                                                          as other_state,
        max(n) filter (where state_code <> filed_state)                                   as other_state_mentions
    from hits
    group by 1, 2
)

select *
from per_video
where other_state_mentions >= 3
  and other_state_mentions >= 3 * greatest(filed_state_mentions, 1)
