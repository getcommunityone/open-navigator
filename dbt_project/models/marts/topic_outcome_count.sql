{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'topics', 'serving'],
        contract={'enforced': true},
        indexes=[
            {'columns': ['topic_id', 'state_code'], 'type': 'btree'}
        ]
    )
}}

/*
    Precomputed national and per-state counts for GET /api/topics/{topic}/outcomes (#3533).

    Grain: one row per (topic_id, state_code, step, label), with state_code NULL for national.
    Surrogate PK `topic_outcome_count_id = md5(topic_id || '|' || coalesce(state_code, '') || '|' || step || '|' || label)`
    because Postgres primary keys cannot include nullable columns.

    Steps and labels:
      - meetings:        label = 'total' (data-centers from data_center_meeting_mention minus student_event_video;
                         other topics from topic_meeting_year)
      - public_lean:     label in ('against', 'for', 'split', 'silent', 'other') using PUBLIC_STANCE_SQL (#1705)
      - official_action: label = raw outcome (dc_outcome for data-centers, outcome_group for other topics),
                         excluding excluded_no_item (and no_data_center_item for data-centers)
      - bills:           label = bill status (enacted, passed_chamber, pending, failed, ...)
      - links:           label in ('meetings', 'bills', 'method:<match_method>')
      - upcoming:        label in ('upcoming', 'pending_bills', 'covered') where 'covered' (national only)
                         records that topic_upcoming covers the topic: it has a row for it (#2633), or the topic is
                         curated, which the build always covers (#2672)
*/

with dc_topic as (
    select topic_id::integer as topic_id
    from {{ ref('civicsearch_topic') }}
    where query_id = 'data-centers'
    limit 1
),

-- 1. Meetings
dc_meetings_base as (
    select
        dc.topic_id,
        k.video_id,
        nullif(trim(k.state_code), '')::char(2) as state_code
    from {{ ref('data_center_meeting_mention') }} k
    cross join dc_topic dc
    where not exists (
        select 1 from {{ ref('student_event_video') }} sv
        where sv.video_id = k.video_id
    )
),

meetings_counts as (
    select topic_id, null::char(2) as state_code, 'meetings'::text as step, 'total'::text as label,
           count(distinct video_id)::integer as n
    from dc_meetings_base
    group by topic_id
    union all
    select topic_id, state_code, 'meetings'::text, 'total'::text,
           count(distinct video_id)::integer
    from dc_meetings_base
    where state_code is not null
    group by topic_id, state_code
    union all
    select k.topic_id::integer, null::char(2), 'meetings'::text, 'total'::text,
           coalesce(sum(k.meetings), 0)::integer
    from {{ ref('topic_meeting_year') }} k
    join {{ ref('civicsearch_topic') }} t on t.topic_id = k.topic_id
    where k.topic_id is distinct from (select topic_id from dc_topic)
    group by k.topic_id
    union all
    select k.topic_id::integer, nullif(trim(k.state_code), '')::char(2), 'meetings'::text, 'total'::text,
           coalesce(sum(k.meetings), 0)::integer
    from {{ ref('topic_meeting_year') }} k
    join {{ ref('civicsearch_topic') }} t on t.topic_id = k.topic_id
    where k.topic_id is distinct from (select topic_id from dc_topic)
      and nullif(trim(k.state_code), '') is not null
    group by k.topic_id, nullif(trim(k.state_code), '')::char(2)
),

-- 2. Public lean (PUBLIC_STANCE_SQL, #1705)
public_lean_base as (
    select
        dc.topic_id,
        nullif(trim(l.state_code), '')::char(2) as state_code,
        case
            when l.public_against then 'against'
            when l.public_lean in ('mostly_supportive', 'mostly_supported') and coalesce(l.public_lean_p, 0) >= 0.7 then 'for'
            when l.public_lean = 'mixed'
                 or (l.public_lean in ('mostly_opposed', 'mostly_supportive', 'mostly_supported') and coalesce(l.public_lean_p, 0) < 0.7)
                 then 'split'
            when l.public_lean in ('did_not_speak', 'no_public_comment_on_data_center') then 'silent'
            else 'other'
        end as label
    from {{ ref('data_center_meeting_lean') }} l
    cross join dc_topic dc
    union all
    select
        l.topic_id::integer,
        nullif(trim(l.state_code), '')::char(2) as state_code,
        case
            when l.public_against then 'against'
            when l.public_lean in ('mostly_supportive', 'mostly_supported') and coalesce(l.public_lean_p, 0) >= 0.7 then 'for'
            when l.public_lean = 'mixed'
                 or (l.public_lean in ('mostly_opposed', 'mostly_supportive', 'mostly_supported') and coalesce(l.public_lean_p, 0) < 0.7)
                 then 'split'
            when l.public_lean in ('did_not_speak', 'no_public_comment_on_data_center') then 'silent'
            else 'other'
        end as label
    from {{ ref('topic_meeting_lean') }} l
    join {{ ref('civicsearch_topic') }} t on t.topic_id = l.topic_id
    where l.topic_id is distinct from (select topic_id from dc_topic)
),

public_lean_counts as (
    select topic_id, null::char(2) as state_code, 'public_lean'::text as step, label, count(*)::integer as n
    from public_lean_base
    group by topic_id, label
    union all
    select topic_id, state_code, 'public_lean'::text, label, count(*)::integer
    from public_lean_base
    where state_code is not null
    group by topic_id, state_code, label
),

-- 3. Official actions
official_action_base as (
    select
        dc.topic_id,
        nullif(trim(d.state_code), '')::char(2) as state_code,
        coalesce(nullif(trim(d.dc_outcome), ''), 'other') as label
    from {{ ref('data_center_meeting_lean') }} d
    cross join dc_topic dc
    where not coalesce(d.excluded_no_item, false)
      and d.dc_outcome is distinct from 'no_data_center_item'
    union all
    select
        l.topic_id::integer,
        nullif(trim(l.state_code), '')::char(2) as state_code,
        coalesce(nullif(trim(l.outcome_group), ''), 'other') as label
    from {{ ref('topic_meeting_lean') }} l
    join {{ ref('civicsearch_topic') }} t on t.topic_id = l.topic_id
    where l.topic_id is distinct from (select topic_id from dc_topic)
      and not coalesce(l.excluded_no_item, false)
),

official_action_counts as (
    select topic_id, null::char(2) as state_code, 'official_action'::text as step, label, count(*)::integer as n
    from official_action_base
    group by topic_id, label
    union all
    select topic_id, state_code, 'official_action'::text, label, count(*)::integer
    from official_action_base
    where state_code is not null
    group by topic_id, state_code, label
),

-- 4. Bills
bills_base as (
    select
        b.topic_id::integer as topic_id,
        nullif(trim(b.state_code), '')::char(2) as state_code,
        coalesce(nullif(trim(b.status), ''), 'unknown') as status,
        b.bill_id,
        b.year,
        b.last_action_description
    from {{ ref('topic_legislation_bill') }} b
    join {{ ref('civicsearch_topic') }} t on t.topic_id = b.topic_id
),

bills_counts as (
    select topic_id, null::char(2) as state_code, 'bills'::text as step, status as label, count(*)::integer as n
    from bills_base
    group by topic_id, status
    union all
    select topic_id, state_code, 'bills'::text, status, count(*)::integer
    from bills_base
    where state_code is not null
    group by topic_id, state_code, status
),

-- 5. Meeting-bill links
links_national as (
    select
        b.topic_id,
        m.meeting_key,
        m.bill_uid,
        m.match_method
    from {{ ref('meeting_bill_link') }} m
    join (select distinct topic_id, bill_id from bills_base) b
        on b.bill_id = m.bill_uid
),

links_state as (
    select
        b.topic_id,
        b.state_code,
        m.meeting_key,
        m.bill_uid,
        m.match_method
    from {{ ref('meeting_bill_link') }} m
    join (select distinct topic_id, state_code, bill_id from bills_base where state_code is not null) b
        on b.bill_id = m.bill_uid
       and b.state_code = nullif(trim(m.state_code), '')::char(2)
),

links_counts as (
    select topic_id, null::char(2) as state_code, 'links'::text as step, 'meetings'::text as label,
           count(distinct meeting_key)::integer as n
    from links_national
    group by topic_id
    union all
    select topic_id, null::char(2), 'links'::text, 'bills'::text,
           count(distinct bill_uid)::integer
    from links_national
    group by topic_id
    union all
    select topic_id, null::char(2), 'links'::text, 'method:' || match_method,
           count(*)::integer
    from links_national
    where match_method is not null
    group by topic_id, match_method
    union all
    select topic_id, state_code, 'links'::text, 'meetings'::text,
           count(distinct meeting_key)::integer
    from links_state
    group by topic_id, state_code
    union all
    select topic_id, state_code, 'links'::text, 'bills'::text,
           count(distinct bill_uid)::integer
    from links_state
    group by topic_id, state_code
    union all
    select topic_id, state_code, 'links'::text, 'method:' || match_method,
           count(*)::integer
    from links_state
    where match_method is not null
    group by topic_id, state_code, match_method
),

-- 6. Upcoming + pending bills + upcoming coverage
upcoming_base as (
    select
        u.topic_id::integer as topic_id,
        nullif(trim(u.state_code), '')::char(2) as state_code,
        u.item_date
    from {{ ref('topic_upcoming') }} u
    join {{ ref('civicsearch_topic') }} t on t.topic_id = u.topic_id
),

pending_bills_base as (
    select topic_id, state_code
    from bills_base
    where status in ('pending', 'passed_chamber')
      and year >= extract(year from current_date)::int - 1
      and coalesce(last_action_description, '') !~* '(chapter|acts of assembly|signed by (the )?governor|approved by (the )?governor|became law)'
),

upcoming_counts as (
    select topic_id, null::char(2) as state_code, 'upcoming'::text as step, 'upcoming'::text as label,
           count(*)::integer as n
    from upcoming_base
    where item_date >= current_date
    group by topic_id
    union all
    select topic_id, state_code, 'upcoming'::text, 'upcoming'::text,
           count(*)::integer
    from upcoming_base
    where item_date >= current_date and state_code is not null
    group by topic_id, state_code
    union all
    -- Every curated topic is in topic_upcoming's build, so each is covered, with a true 0 when nothing is upcoming (#2672).
    select topic_id, null::char(2), 'upcoming'::text, 'covered'::text, 1::integer
    from (
        select topic_id from upcoming_base
        union
        select topic_id::integer from {{ ref('civicsearch_topic') }}
        where source = 'curated' and exists (select 1 from upcoming_base)  -- a build with no rows covers nothing
    ) as covered_topic
    union all
    select topic_id, null::char(2), 'upcoming'::text, 'pending_bills'::text,
           count(*)::integer
    from pending_bills_base
    group by topic_id
    union all
    select topic_id, state_code, 'upcoming'::text, 'pending_bills'::text,
           count(*)::integer
    from pending_bills_base
    where state_code is not null
    group by topic_id, state_code
),

combined as (
    select * from meetings_counts
    union all
    select * from public_lean_counts
    union all
    select * from official_action_counts
    union all
    select * from bills_counts
    union all
    select * from links_counts
    union all
    select * from upcoming_counts
)

select
    md5(topic_id::text || '|' || coalesce(state_code, '') || '|' || step || '|' || label)::text as topic_outcome_count_id,
    topic_id::integer as topic_id,
    state_code::char(2) as state_code,
    step::text as step,
    label::text as label,
    n::integer as n,
    now()::timestamptz as loaded_at
from combined
where n > 0
