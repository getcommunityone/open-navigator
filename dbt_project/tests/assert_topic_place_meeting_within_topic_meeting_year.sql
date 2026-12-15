-- #3178: for every Tier 1 topic and state, the sum of placed meetings in topic_place_meeting
-- must never exceed the state total in topic_meeting_year (placed meetings are a subset of
-- topic_meeting_year's dated, deduplicated meetings).

with tier1 as (
    select topic_id, query_id
    from {{ ref('civicsearch_topic') }}
    where query_id in (
        'data-centers',
        'license-plate-readers',
        'short-term-rentals',
        'homelessness-and-shelters',
        'traffic-safety',
        'access-to-health-care',
        'jobs-and-workforce'
    )
),

tpm as (
    select topic_id, state_code, sum(meetings) as placed_meetings
    from {{ ref('topic_place_meeting') }}
    where state_code is not null
    group by 1, 2
),

tmy as (
    select topic_id, state_code, sum(meetings) as state_meetings
    from {{ ref('topic_meeting_year') }}
    where state_code is not null
    group by 1, 2
)

select
    t.topic_id,
    t.query_id,
    tpm.state_code,
    tpm.placed_meetings,
    coalesce(tmy.state_meetings, 0) as state_meetings
from tpm
join tier1 as t on t.topic_id = tpm.topic_id
left join tmy on tmy.topic_id = tpm.topic_id and tmy.state_code = tpm.state_code
where tpm.placed_meetings > coalesce(tmy.state_meetings, 0)
