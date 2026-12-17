/*
    public.topic_place_reading — what the Claude meeting reads (Pass 2, #3042) found on a topic's sub-questions in a
    place (#3076, plan #3040 section 7). Grain: one row per (topic_id, proposition_slug, jurisdiction_id), where
    proposition_slug is a sub-question slug, or 'all' for the whole topic (the only grain that carries votes).

    PLACE: the government each read meeting's recording is attached to (meeting_reading.jurisdiction_id, from
    meeting_video_jurisdiction), keyed as topic_place_meeting keys it: jurisdiction_id with geoid, county_name,
    latitude and longitude. A county government has its geoid; a city or town has coordinates and the maps place it in
    its county by point-in-polygon (jurisdictions has no city -> county link). A read meeting with no attached government
    is not here.

    COVERAGE (so a reader can say what the counts mean): meetings_read is the meetings read at the place THAT ARE ON THE
    TOPIC (#3157): a read meeting that topic_transcript_link ties to the topic, or whose Pass 2 reading found a side or
    a vote on the topic (so a meeting the keyword linker missed but Pass 2 found still counts). It is not every meeting
    read at the government. meetings_discussed is the meetings found on the topic there: topic_place_meeting.meetings
    plus the read meetings only Pass 2 found, and never less than meetings_read, so read <= found on every row (a dbt
    test); recorded_meetings is every recorded meeting at the place (recorded_meeting_year, all years).
    meets_floor = recorded_meetings >= 20 and meetings_discussed >= 3 (CLAUDE.md "Trends Are Shares"). These are counts
    for one load of the reads, not a period, and are never to be compared across places or over time as raw counts.

    TOPIC: a side counts under the topic its question is asked under (topic_question, #3077), so a topic's 'all' row
    covers every question the Question menu lists, whatever the slug's prefix.

    COUNTS: meetings_public_for / _against / _mixed are meetings where public speakers took that side only / the other
    side only / both. speakers_* count distinct (meeting, speaker) pairs, never people across meetings. asked_question
    sides are in neither. votes_passed / votes_failed are the meeting_reading_vote derived outcomes on items of the
    topic; null on a sub-question row, which has no vote of its own. A vote on an item of a topic with no question in
    topic_question is not counted and makes no row (#3167): every row's topic_id is in topic_question.

    OPENPUBLICA (#3294): Open Publica's own public comments on data centers (`data_center_openpublica_comment`,
    `side in ('for', 'against')` only — `concerns_only` and unclear are never counted as a side) are merged into the
    data-centers `'all'` grain. A meeting already covered by a Claude read (matching `'openpublica:' || meeting_id`,
    `meeting_openpublica.video_id`, or `(jurisdiction_id, meeting_date)`) is excluded so no meeting is double counted.
    `speakers_source` records `'reads'`, `'openpublica'`, or `'both'`.

    OPENPUBLICA ON A TOPIC'S OWN QUESTIONS (#3933): `openpublica_comment_question_side` (an Open Publica resident comment
    read against the topic's questions) is counted at each question's row and, once per side, at the topic's `'all'` row.
    Data centers are the exception at `'all'` (#4133): that row counts only `data_center_openpublica_comment.side`, where a
    comment whose answers disagree has no side (#4040), so it matches the data center map.
    Each comment is one speaker (a 'mixed' comment has one on each side). A meeting whose comments were read that way is a
    meeting read, when it is on the topic by the same rule as any other: the keyword linker ties it, or a side was found.

    PK : topic_place_reading_id = md5(topic_id|proposition_slug|jurisdiction_id)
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

place_read as (
    select jurisdiction_id, max(loaded_at) as loaded_at
    from read_meeting
    group by jurisdiction_id
),

-- #3077: a side is filed under the topic its question is ASKED under (topic_question), not its slug's prefix, so
-- local-taxation.abatement counts for Jobs and workforce and water-fluoridation.p1-fluoridate for Access to health care.
-- A slug no topic asks (none today) keeps its prefix topic.
side as (
    select
        coalesce(q.topic_id, s.topic_id) as topic_id,
        s.proposition_slug, m.jurisdiction_id, s.video_id,
        -- #3396: one person across a meeting's 30-minute slices counts once when the speaker map joined their labels
        coalesce(s.speaker_meeting_label, s.speaker_label) as speaker_label,
        s.speaker_group, s.side
    from {{ ref('meeting_reading_side') }} as s
    join read_meeting as m on m.video_id = s.video_id and m.prompt_version = s.prompt_version
    left join {{ ref('topic_question') }} as q on q.proposition_slug = s.proposition_slug
    where coalesce(q.topic_id, s.topic_id) is not null
),

side_meeting as (
    select
        topic_id, proposition_slug, jurisdiction_id, video_id,
        bool_or(speaker_group = 'public' and side = 'for')      as pub_for,
        bool_or(speaker_group = 'public' and side = 'against')  as pub_against
    from side
    group by 1, 2, 3, 4
),

side_slug as (
    select
        s.topic_id, s.proposition_slug, s.jurisdiction_id,
        count(distinct s.video_id)                                                          as meetings_with_sides,
        count(distinct (s.video_id, s.speaker_label)) filter (where s.speaker_group = 'public' and s.side = 'for')       as speakers_public_for,
        count(distinct (s.video_id, s.speaker_label)) filter (where s.speaker_group = 'public' and s.side = 'against')   as speakers_public_against,
        count(distinct (s.video_id, s.speaker_label)) filter (where s.speaker_group = 'official' and s.side = 'for')     as speakers_official_for,
        count(distinct (s.video_id, s.speaker_label)) filter (where s.speaker_group = 'official' and s.side = 'against') as speakers_official_against
    from side as s
    group by 1, 2, 3
),

side_slug_meeting as (
    select
        topic_id, proposition_slug, jurisdiction_id,
        count(*) filter (where pub_for and not pub_against)   as meetings_public_for,
        count(*) filter (where pub_against and not pub_for)   as meetings_public_against,
        count(*) filter (where pub_for and pub_against)       as meetings_public_mixed
    from side_meeting
    group by 1, 2, 3
),

side_all_meeting as (
    select
        topic_id, jurisdiction_id, video_id,
        bool_or(pub_for) as pub_for, bool_or(pub_against) as pub_against
    from side_meeting
    group by 1, 2, 3
),

side_all as (
    select
        s.topic_id, 'all'::text as proposition_slug, s.jurisdiction_id,
        count(distinct s.video_id)                                                          as meetings_with_sides,
        count(distinct (s.video_id, s.speaker_label)) filter (where s.speaker_group = 'public' and s.side = 'for')       as speakers_public_for,
        count(distinct (s.video_id, s.speaker_label)) filter (where s.speaker_group = 'public' and s.side = 'against')   as speakers_public_against,
        count(distinct (s.video_id, s.speaker_label)) filter (where s.speaker_group = 'official' and s.side = 'for')     as speakers_official_for,
        count(distinct (s.video_id, s.speaker_label)) filter (where s.speaker_group = 'official' and s.side = 'against') as speakers_official_against
    from side as s
    group by 1, 3
),

side_all_meeting_agg as (
    select
        topic_id, 'all'::text as proposition_slug, jurisdiction_id,
        count(*) filter (where pub_for and not pub_against)   as meetings_public_for,
        count(*) filter (where pub_against and not pub_for)   as meetings_public_against,
        count(*) filter (where pub_for and pub_against)       as meetings_public_mixed
    from side_all_meeting
    group by 1, 3
),

-- #3294: Open Publica data-center public comments with a clear side ('for' or 'against' only;
-- concerns_only and unclear are excluded). Any meeting already covered by a Claude read
-- (by video_id or by (jurisdiction_id, meeting_date)) is left out so no meeting is double counted.
openpublica_side as (
    select
        dc.topic_id::integer                                       as topic_id,
        'all'::text                                                as proposition_slug,
        c.jurisdiction_id,
        'openpublica:' || c.meeting_id                             as video_id,
        c.data_center_openpublica_comment_id                       as speaker_label,
        'public'::text                                             as speaker_group,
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

-- #3933: Open Publica comments read against the topic's own questions. The mart already leaves out meetings read in full.
openpublica_question as (
    select
        topic_id, proposition_slug, jurisdiction_id, video_id,
        openpublica_meeting_comment_id as speaker_label,
        unnest(case when side = 'mixed' then array['for', 'against'] else array[side] end) as side
    from {{ ref('openpublica_comment_question_side') }}
    where jurisdiction_id is not null
),

openpublica_row as (
    select topic_id, proposition_slug, jurisdiction_id, video_id, speaker_label, side from openpublica_side
    union
    select topic_id, proposition_slug, jurisdiction_id, video_id, speaker_label, side
    from openpublica_question where side in ('for', 'against')
    union
    select topic_id, 'all'::text, jurisdiction_id, video_id, speaker_label, side
    from openpublica_question
    where side in ('for', 'against')
      -- #4133: data centers' 'all' side is the one #4040 decided (no side when a comment's answers disagree),
      -- and openpublica_side above already carries it
      and topic_id not in (select topic_id from dc_topic)
),

openpublica_meeting as (
    select
        topic_id, proposition_slug, jurisdiction_id, video_id,
        bool_or(side = 'for')                   as pub_for,
        bool_or(side = 'against')               as pub_against,
        count(*) filter (where side = 'for')     as speakers_for,
        count(*) filter (where side = 'against') as speakers_against
    from openpublica_row
    group by 1, 2, 3, 4
),

openpublica_sides as (
    select
        topic_id, proposition_slug, jurisdiction_id,
        count(*)                                            as meetings_with_sides,
        sum(speakers_for)                                   as speakers_public_for,
        sum(speakers_against)                               as speakers_public_against,
        count(*) filter (where pub_for and not pub_against) as meetings_public_for,
        count(*) filter (where pub_against and not pub_for) as meetings_public_against,
        count(*) filter (where pub_for and pub_against)     as meetings_public_mixed
    from openpublica_meeting
    group by 1, 2, 3
),

read_sides as (
    select * from side_slug join side_slug_meeting using (topic_id, proposition_slug, jurisdiction_id)
    union all
    select * from side_all join side_all_meeting_agg using (topic_id, proposition_slug, jurisdiction_id)
),

sides as (
    select
        topic_id, proposition_slug, jurisdiction_id,
        coalesce(r.meetings_with_sides, 0) + coalesce(op.meetings_with_sides, 0)          as meetings_with_sides,
        coalesce(r.speakers_public_for, 0) + coalesce(op.speakers_public_for, 0)          as speakers_public_for,
        coalesce(r.speakers_public_against, 0) + coalesce(op.speakers_public_against, 0)  as speakers_public_against,
        coalesce(r.speakers_official_for, 0)                                              as speakers_official_for,
        coalesce(r.speakers_official_against, 0)                                          as speakers_official_against,
        coalesce(r.meetings_public_for, 0) + coalesce(op.meetings_public_for, 0)          as meetings_public_for,
        coalesce(r.meetings_public_against, 0) + coalesce(op.meetings_public_against, 0)  as meetings_public_against,
        coalesce(r.meetings_public_mixed, 0) + coalesce(op.meetings_public_mixed, 0)      as meetings_public_mixed,
        (r.meetings_with_sides is not null)                                               as has_reads_sides,
        (op.meetings_with_sides is not null)                                              as has_openpublica_sides
    from read_sides as r
    full outer join openpublica_sides as op using (topic_id, proposition_slug, jurisdiction_id)
),

-- #3157: the read meetings that are ON a topic: tied to it by the keyword linker, or found on it by Pass 2 (a side or a
-- vote filed under it). A topic's 'all' row and its sub-question rows share the count (each read covers every question).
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
    select
        topic_id, jurisdiction_id,
        count(*)::integer as meetings_read,
        -- #3933: the ones read in full, so a place with only Open Publica comments isn't said to have both sources
        count(*) filter (where video_id in (select video_id from read_meeting))::integer as full_reads
    from (
        select topic_id, jurisdiction_id, video_id from read_linked
        union
        select topic_id, jurisdiction_id, video_id from read_pass2
    ) as u
    group by 1, 2
),

-- Pass 2 found these on the topic but the keyword linker did not, so topic_place_meeting does not count them as found.
pass2_only as (
    select p.topic_id, p.jurisdiction_id, count(*)::integer as meetings
    from read_pass2 as p
    where not exists (
        select 1 from {{ ref('topic_transcript_link') }} as l where l.topic_id = p.topic_id and l.video_id = p.video_id
    )
    group by 1, 2
),

vote as (
    select
        v.topic_id, 'all'::text as proposition_slug, m.jurisdiction_id,
        count(*) filter (where v.derived_outcome = 'passed')::integer as votes_passed,
        count(*) filter (where v.derived_outcome = 'failed')::integer as votes_failed
    from {{ ref('meeting_reading_vote') }} as v
    join read_meeting as m on m.video_id = v.video_id and m.prompt_version = v.prompt_version
    where v.topic_id is not null
      -- #3167: as discussed below, only topics Pass 2 asks questions about; a vote on an item of any other topic
      -- (Local taxation) is dropped here, or it alone would make a row whose meetings_read reads as measured
      and v.topic_id in (select topic_id from {{ ref('topic_question') }})
    group by 1, 3
),

discussed as (
    select d.topic_id, 'all'::text as proposition_slug, d.jurisdiction_id
    from {{ ref('topic_place_meeting') }} as d
    where d.meetings > 0 and d.jurisdiction_id in (select jurisdiction_id from place_read)
      -- only topics Pass 2 asks sub-questions about (topic_question, #3077: all 7 Tier 1 topics, with or without a
      -- side yet); for the rest meetings_read would read as measured when nothing was asked
      and d.topic_id in (select topic_id from {{ ref('topic_question') }})
),

on_topic as (
    select topic_id, 'all'::text as proposition_slug, jurisdiction_id
    from read_on_topic
    where topic_id in (select topic_id from {{ ref('topic_question') }})
),

keys as (
    select topic_id, proposition_slug, jurisdiction_id from sides
    union
    select topic_id, proposition_slug, jurisdiction_id from on_topic
    union
    select topic_id, proposition_slug, jurisdiction_id from vote
    union
    select topic_id, proposition_slug, jurisdiction_id from discussed
),

recorded as (
    select jurisdiction_id, sum(recorded_meetings)::integer as recorded_meetings
    from {{ ref('recorded_meeting_year') }}
    group by 1
)

select
    md5(k.topic_id::text || '|' || k.proposition_slug || '|' || k.jurisdiction_id)::text as topic_place_reading_id,
    k.topic_id::integer                                                    as topic_id,
    k.proposition_slug::text                                               as proposition_slug,
    k.jurisdiction_id::text                                                as jurisdiction_id,
    j.state_code::text                                                     as state_code,
    j.state_name::text                                                     as state,
    coalesce(nullif(trim(j.name), ''), j.display_name)::text               as jurisdiction_name,
    j.jurisdiction_type::text                                              as jurisdiction_type,
    j.geoid::text                                                          as geoid,
    j.county_name::text                                                    as county_name,
    j.latitude::double precision                                           as latitude,
    j.longitude::double precision                                          as longitude,
    coalesce(rt.meetings_read, 0)::integer                                 as meetings_read,
    coalesce(s.meetings_with_sides, 0)::integer                            as meetings_with_sides,
    coalesce(s.meetings_public_for, 0)::integer                            as meetings_public_for,
    coalesce(s.meetings_public_against, 0)::integer                        as meetings_public_against,
    coalesce(s.meetings_public_mixed, 0)::integer                          as meetings_public_mixed,
    coalesce(s.speakers_public_for, 0)::integer                            as speakers_public_for,
    coalesce(s.speakers_public_against, 0)::integer                        as speakers_public_against,
    coalesce(s.speakers_official_for, 0)::integer                          as speakers_official_for,
    coalesce(s.speakers_official_against, 0)::integer                      as speakers_official_against,
    case when k.proposition_slug = 'all' then coalesce(v.votes_passed, 0) end::integer as votes_passed,
    case when k.proposition_slug = 'all' then coalesce(v.votes_failed, 0) end::integer as votes_failed,
    greatest(
        coalesce(d.meetings, 0) + coalesce(po.meetings, 0),
        coalesce(rt.meetings_read, 0),
        coalesce(s.meetings_with_sides, 0)
    )::integer                                                             as meetings_discussed,
    coalesce(rc.recorded_meetings, 0)::integer                             as recorded_meetings,
    (coalesce(rc.recorded_meetings, 0) >= 20
        and greatest(
            coalesce(d.meetings, 0) + coalesce(po.meetings, 0),
            coalesce(rt.meetings_read, 0),
            coalesce(s.meetings_with_sides, 0)
        ) >= 3)::boolean                                                   as meets_floor,
    (case
        when coalesce(s.has_openpublica_sides, false)
             and (coalesce(s.has_reads_sides, false) or coalesce(rt.full_reads, 0) > 0)
            then 'both'
        when coalesce(s.has_openpublica_sides, false) or (coalesce(rt.meetings_read, 0) > 0 and rt.full_reads = 0)
            then 'openpublica'
        else 'reads'
    end)::text                                                             as speakers_source,
    coalesce(pr.loaded_at, current_timestamp)::timestamptz                 as loaded_at
from keys as k
left join place_read as pr on pr.jurisdiction_id = k.jurisdiction_id
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = k.jurisdiction_id
left join sides as s
    on s.topic_id = k.topic_id and s.proposition_slug = k.proposition_slug and s.jurisdiction_id = k.jurisdiction_id
left join vote as v
    on v.topic_id = k.topic_id and v.proposition_slug = k.proposition_slug and v.jurisdiction_id = k.jurisdiction_id
left join {{ ref('topic_place_meeting') }} as d
    on d.topic_id = k.topic_id and d.jurisdiction_id = k.jurisdiction_id
left join read_on_topic as rt on rt.topic_id = k.topic_id and rt.jurisdiction_id = k.jurisdiction_id
left join pass2_only as po on po.topic_id = k.topic_id and po.jurisdiction_id = k.jurisdiction_id
left join recorded as rc on rc.jurisdiction_id = k.jurisdiction_id
