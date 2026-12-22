/*
    public.topic_meeting_reading — per-meeting rows behind public.topic_place_reading (#3036).
    Built from the exact same checked Claude meeting reads (Pass 2, #3042/#3076) and Open Publica
    comments (#3294/#3933/#4133) as topic_place_reading, keeping meeting_date so the home topic
    map API (/api/topics/{topic}/question-readings) can count a period (past 3 months, past year,
    or all time) without mixing undated historical archives with recent timed meetings.

    GRAIN: one row per (topic_id, proposition_slug, jurisdiction_id, video_id), where
    proposition_slug is a sub-question slug or 'all' for the whole topic (the only grain carrying
    votes_passed, votes_failed and is_read_on_topic). Counts only: no words and no names.

    PK : topic_meeting_reading_id = md5(topic_id|proposition_slug|jurisdiction_id|video_id)
    FK : topic_id -> civicsearch_topic; jurisdiction_id -> jurisdictions
*/

with dc_topic as (
    select topic_id
    from {{ ref('civicsearch_topic') }}
    where query_id = 'data-centers'
    limit 1
),

read_meeting as (
    select
        mr.video_id,
        mr.prompt_version,
        mr.jurisdiction_id,
        mr.loaded_at,
        coalesce(msm.meeting_date, rm_int.meeting_date) as meeting_date
    from {{ ref('meeting_reading') }} as mr
    left join {{ ref('meeting_source_map') }} as msm on msm.source_id = mr.video_id
    left join {{ ref('int_recorded_meeting') }} as rm_int on rm_int.video_id = mr.video_id
    where mr.jurisdiction_id is not null and mr.is_public_meeting is not false
),

-- #3077: a side is filed under the topic its question is ASKED under (topic_question).
side as (
    select
        coalesce(q.topic_id, s.topic_id) as topic_id,
        s.proposition_slug,
        m.jurisdiction_id,
        s.video_id,
        -- #3396: one person across a meeting's 30-minute slices counts once when joined.
        coalesce(s.speaker_meeting_label, s.speaker_label) as speaker_label,
        s.speaker_group,
        s.side
    from {{ ref('meeting_reading_side') }} as s
    join read_meeting as m on m.video_id = s.video_id and m.prompt_version = s.prompt_version
    left join {{ ref('topic_question') }} as q on q.proposition_slug = s.proposition_slug
    where coalesce(q.topic_id, s.topic_id) is not null
),

side_slug_meeting as (
    select
        s.topic_id,
        s.proposition_slug,
        s.jurisdiction_id,
        s.video_id,
        bool_or(s.speaker_group = 'public' and s.side = 'for')     as pub_for,
        bool_or(s.speaker_group = 'public' and s.side = 'against') as pub_against,
        count(distinct s.speaker_label) filter (where s.speaker_group = 'public' and s.side = 'for')::integer       as speakers_public_for,
        count(distinct s.speaker_label) filter (where s.speaker_group = 'public' and s.side = 'against')::integer   as speakers_public_against,
        count(distinct s.speaker_label) filter (where s.speaker_group = 'official' and s.side = 'for')::integer     as speakers_official_for,
        count(distinct s.speaker_label) filter (where s.speaker_group = 'official' and s.side = 'against')::integer as speakers_official_against
    from side as s
    group by 1, 2, 3, 4
),

side_all_meeting as (
    select
        s.topic_id,
        'all'::text as proposition_slug,
        s.jurisdiction_id,
        s.video_id,
        bool_or(s.speaker_group = 'public' and s.side = 'for')     as pub_for,
        bool_or(s.speaker_group = 'public' and s.side = 'against') as pub_against,
        count(distinct s.speaker_label) filter (where s.speaker_group = 'public' and s.side = 'for')::integer       as speakers_public_for,
        count(distinct s.speaker_label) filter (where s.speaker_group = 'public' and s.side = 'against')::integer   as speakers_public_against,
        count(distinct s.speaker_label) filter (where s.speaker_group = 'official' and s.side = 'for')::integer     as speakers_official_for,
        count(distinct s.speaker_label) filter (where s.speaker_group = 'official' and s.side = 'against')::integer as speakers_official_against
    from side as s
    group by 1, 3, 4
),

read_sides as (
    select * from side_slug_meeting
    union all
    select * from side_all_meeting
),

-- #3294: Open Publica data-center public comments with a clear side ('for' or 'against').
openpublica_side as (
    select
        dc.topic_id::integer                 as topic_id,
        'all'::text                          as proposition_slug,
        c.jurisdiction_id,
        'openpublica:' || c.meeting_id       as video_id,
        c.meeting_date,
        c.data_center_openpublica_comment_id as speaker_label,
        'public'::text                       as speaker_group,
        c.side
    from {{ ref('data_center_openpublica_comment') }} as c
    cross join dc_topic as dc
    join {{ ref('meeting_openpublica') }} as mo on mo.meeting_id = c.meeting_id
    where c.jurisdiction_id is not null
      and c.side in ('for', 'against')
      and not exists (
          select 1
          from read_meeting as rm
          where rm.video_id = 'openpublica:' || c.meeting_id
             or (mo.video_id is not null and rm.video_id = mo.video_id)
             or (
                 c.meeting_date is not null
                 and rm.meeting_date = c.meeting_date
                 and rm.jurisdiction_id = c.jurisdiction_id
             )
      )
),

-- #3933: Open Publica comments read against the topic's own questions.
openpublica_question as (
    select
        topic_id,
        proposition_slug,
        jurisdiction_id,
        video_id,
        meeting_date,
        openpublica_meeting_comment_id as speaker_label,
        unnest(case when side = 'mixed' then array['for', 'against'] else array[side] end) as side
    from {{ ref('openpublica_comment_question_side') }}
    where jurisdiction_id is not null
),

openpublica_row as (
    select topic_id, proposition_slug, jurisdiction_id, video_id, meeting_date, speaker_label, side
    from openpublica_side
    union
    select topic_id, proposition_slug, jurisdiction_id, video_id, meeting_date, speaker_label, side
    from openpublica_question
    where side in ('for', 'against')
    union
    select topic_id, 'all'::text, jurisdiction_id, video_id, meeting_date, speaker_label, side
    from openpublica_question
    where side in ('for', 'against')
      -- #4133: data centers' 'all' side comes from openpublica_side above (#4040).
      and topic_id not in (select topic_id from dc_topic)
),

openpublica_dates as (
    select
        topic_id,
        jurisdiction_id,
        video_id,
        max(meeting_date) as meeting_date
    from (
        select topic_id, jurisdiction_id, video_id, meeting_date from openpublica_side
        union all
        select topic_id, jurisdiction_id, video_id, meeting_date from openpublica_question
    ) as d
    where meeting_date is not null
    group by 1, 2, 3
),

openpublica_meeting as (
    select
        topic_id,
        proposition_slug,
        jurisdiction_id,
        video_id,
        bool_or(side = 'for')                             as pub_for,
        bool_or(side = 'against')                         as pub_against,
        count(*) filter (where side = 'for')::integer     as speakers_public_for,
        count(*) filter (where side = 'against')::integer as speakers_public_against
    from openpublica_row
    group by 1, 2, 3, 4
),

-- #3157: read meetings that are ON a topic (keyword linker or Pass 2 side/vote/OP side).
read_linked as (
    select distinct l.topic_id, m.jurisdiction_id, m.video_id
    from read_meeting as m
    join {{ ref('topic_transcript_link') }} as l on l.video_id = m.video_id
    union
    select distinct o.topic_id, o.jurisdiction_id, o.video_id
    from openpublica_question as o
    join {{ ref('topic_transcript_link') }} as l on l.topic_id = o.topic_id and l.video_id = o.video_id
),

read_pass2 as (
    select distinct topic_id, jurisdiction_id, video_id from side
    union
    select distinct v.topic_id, m.jurisdiction_id, v.video_id
    from {{ ref('meeting_reading_vote') }} as v
    join read_meeting as m on m.video_id = v.video_id and m.prompt_version = v.prompt_version
    where v.topic_id is not null
    union
    select distinct topic_id, jurisdiction_id, video_id from openpublica_question where side in ('for', 'against')
),

read_on_topic as (
    select distinct
        u.topic_id,
        'all'::text as proposition_slug,
        u.jurisdiction_id,
        u.video_id
    from (
        select topic_id, jurisdiction_id, video_id from read_linked
        union
        select topic_id, jurisdiction_id, video_id from read_pass2
    ) as u
    where u.topic_id in (select topic_id from {{ ref('topic_question') }})
),

vote as (
    select
        v.topic_id,
        'all'::text as proposition_slug,
        m.jurisdiction_id,
        v.video_id,
        count(*) filter (where v.derived_outcome = 'passed')::integer as votes_passed,
        count(*) filter (where v.derived_outcome = 'failed')::integer as votes_failed
    from {{ ref('meeting_reading_vote') }} as v
    join read_meeting as m on m.video_id = v.video_id and m.prompt_version = v.prompt_version
    where v.topic_id is not null
      and v.topic_id in (select topic_id from {{ ref('topic_question') }})
    group by 1, 3, 4
),

keys as (
    select topic_id, proposition_slug, jurisdiction_id, video_id from read_sides
    union
    select topic_id, proposition_slug, jurisdiction_id, video_id from openpublica_meeting
    union
    select topic_id, proposition_slug, jurisdiction_id, video_id from read_on_topic
    union
    select topic_id, proposition_slug, jurisdiction_id, video_id from vote
)

select
    md5(k.topic_id::text || '|' || k.proposition_slug || '|' || k.jurisdiction_id || '|' || k.video_id)::text
                                                                        as topic_meeting_reading_id,
    k.topic_id::integer                                                 as topic_id,
    k.proposition_slug::text                                            as proposition_slug,
    k.jurisdiction_id::text                                             as jurisdiction_id,
    k.video_id::text                                                    as video_id,
    (case when rm.video_id is not null then 'reads' else 'openpublica' end)::text
                                                                        as source,
    j.state_code::text                                                  as state_code,
    j.state_name::text                                                  as state,
    coalesce(nullif(trim(j.name), ''), j.display_name)::text            as jurisdiction_name,
    j.jurisdiction_type::text                                           as jurisdiction_type,
    j.geoid::text                                                       as geoid,
    j.county_name::text                                                 as county_name,
    j.latitude::double precision                                        as latitude,
    j.longitude::double precision                                       as longitude,
    coalesce(rm.meeting_date, opd.meeting_date)::date                   as meeting_date,
    (rt.video_id is not null)::boolean                                  as is_read_on_topic,
    (r.video_id is not null or op.video_id is not null)::boolean        as has_sides,
    (case
        when (coalesce(r.pub_for, false) or coalesce(op.pub_for, false))
         and (coalesce(r.pub_against, false) or coalesce(op.pub_against, false))
            then 'mixed'
        when coalesce(r.pub_for, false) or coalesce(op.pub_for, false)
            then 'for'
        when coalesce(r.pub_against, false) or coalesce(op.pub_against, false)
            then 'against'
    end)::text                                                          as public_side,
    (coalesce(r.speakers_public_for, 0) + coalesce(op.speakers_public_for, 0))::integer
                                                                        as speakers_public_for,
    (coalesce(r.speakers_public_against, 0) + coalesce(op.speakers_public_against, 0))::integer
                                                                        as speakers_public_against,
    coalesce(r.speakers_official_for, 0)::integer                       as speakers_official_for,
    coalesce(r.speakers_official_against, 0)::integer                   as speakers_official_against,
    case when k.proposition_slug = 'all' then coalesce(v.votes_passed, 0) end::integer
                                                                        as votes_passed,
    case when k.proposition_slug = 'all' then coalesce(v.votes_failed, 0) end::integer
                                                                        as votes_failed,
    coalesce(rm.loaded_at, current_timestamp)::timestamptz              as loaded_at
from keys as k
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = k.jurisdiction_id
left join read_meeting as rm on rm.video_id = k.video_id and rm.jurisdiction_id = k.jurisdiction_id
left join openpublica_dates as opd
    on opd.topic_id = k.topic_id and opd.jurisdiction_id = k.jurisdiction_id and opd.video_id = k.video_id
left join read_sides as r
    on r.topic_id = k.topic_id and r.proposition_slug = k.proposition_slug
   and r.jurisdiction_id = k.jurisdiction_id and r.video_id = k.video_id
left join openpublica_meeting as op
    on op.topic_id = k.topic_id and op.proposition_slug = k.proposition_slug
   and op.jurisdiction_id = k.jurisdiction_id and op.video_id = k.video_id
left join read_on_topic as rt
    on rt.topic_id = k.topic_id and rt.proposition_slug = k.proposition_slug
   and rt.jurisdiction_id = k.jurisdiction_id and rt.video_id = k.video_id
left join vote as v
    on v.topic_id = k.topic_id and v.proposition_slug = k.proposition_slug
   and v.jurisdiction_id = k.jurisdiction_id and v.video_id = k.video_id
