{#
  Served data center recordings whose captions name another state far more often than the state they are filed under
  (#3008, #3329): the unit builder's rule (#3006, #3025, reading_units.other_state, video part). Another state is named at
  least 3 times, and at least 3 times as often as the filed state (counted as 1 when it is never named). "West Virginia" is
  matched as its own name, so it never counts as Virginia. A word boundary keeps Kansas from matching inside Arkansas.

  state_filter: a SQL condition on state_code, the filed state.
  Reviewed false alarms are in the seed reviewed_other_state_mention, by recording or by place.
#}
{% macro recordings_naming_another_state(state_filter) %}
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
    select video_id, state_code, jurisdiction_id from {{ ref('data_center_meeting_mention') }}
    union
    select video_id, state_code, jurisdiction_id from {{ ref('data_center_comment') }}
),

checked as (
    select video_id, state_code as filed_state, max(jurisdiction_id::text) as jurisdiction_id
    from served
    where {{ state_filter }}
    group by 1, 2
),

hits as (
    select c.video_id, c.filed_state, c.jurisdiction_id, s.state_code, count(*) as n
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
    group by 1, 2, 3, 4
),

per_video as (
    select
        video_id,
        filed_state,
        jurisdiction_id,
        coalesce(max(n) filter (where state_code = filed_state), 0)                       as filed_state_mentions,
        (array_agg(state_code order by n desc, state_code) filter (where state_code <> filed_state))[1]
                                                                                          as other_state,
        max(n) filter (where state_code <> filed_state)                                   as other_state_mentions
    from hits
    group by 1, 2, 3
)

select p.*
from per_video as p
where p.other_state_mentions >= 3
  and p.other_state_mentions >= 3 * greatest(p.filed_state_mentions, 1)
  -- Reviewed: the filing is right (#3329). The filed state is part of the match, so a recording that is
  -- moved to another state is checked again.
  and not exists (
      select 1
      from {{ ref('reviewed_other_state_mention') }} as r
      where r.filed_state = p.filed_state
        and r.other_state = p.other_state
        and (nullif(trim(r.video_id), '') = p.video_id or nullif(trim(r.jurisdiction_id), '') = p.jurisdiction_id)
  )
{% endmacro %}
