/*
    public.topic_place_reading — what the Claude meeting reads (Pass 2, #3042) found on a topic's sub-questions in a
    place (#3076, plan #3040 section 7). Grain: one row per (topic_id, proposition_slug, jurisdiction_id), where
    proposition_slug is a sub-question slug, or 'all' for the whole topic (the only grain that carries votes).

    PLACE: the government each read meeting's recording is attached to (meeting_reading.jurisdiction_id, from
    meeting_video_jurisdiction), keyed as topic_place_meeting keys it: jurisdiction_id with geoid, county_name,
    latitude and longitude. A county government has its geoid; a city or town has coordinates and the maps place it in
    its county by point-in-polygon (jurisdictions has no city -> county link). A read meeting with no attached government
    is not here.

    COVERAGE (so a reader can say what the counts mean): meetings_read is every meeting read at the place, because each
    read covers every sub-question; meetings_discussed is topic_place_meeting.meetings, the meetings our transcripts tie
    to the topic there; recorded_meetings is every recorded meeting at the place (recorded_meeting_year, all years).
    meets_floor = recorded_meetings >= 20 and meetings_discussed >= 3 (CLAUDE.md "Trends Are Shares"). These are counts
    for one load of the reads, not a period, and are never to be compared across places or over time as raw counts.

    TOPIC: a side counts under the topic its question is asked under (topic_question, #3077), so a topic's 'all' row
    covers every question the Question menu lists, whatever the slug's prefix.

    COUNTS: meetings_public_for / _against / _mixed are meetings where public speakers took that side only / the other
    side only / both. speakers_* count distinct (meeting, speaker) pairs, never people across meetings. asked_question
    sides are in neither. votes_passed / votes_failed are the meeting_reading_vote derived outcomes on items of the
    topic; null on a sub-question row, which has no vote of its own. A vote on an item of a topic with no question in
    topic_question is not counted and makes no row (#3167): every row's topic_id is in topic_question.

    PK : topic_place_reading_id = md5(topic_id|proposition_slug|jurisdiction_id)
    FK : topic_id -> civicsearch_topic; jurisdiction_id -> jurisdictions
*/

with read_meeting as (
    select video_id, prompt_version, jurisdiction_id, loaded_at
    from {{ ref('meeting_reading') }}
    where jurisdiction_id is not null and is_public_meeting is not false
),

place_read as (
    select jurisdiction_id, count(*) as meetings_read, max(loaded_at) as loaded_at
    from read_meeting
    group by jurisdiction_id
),

-- #3077: a side is filed under the topic its question is ASKED under (topic_question), not its slug's prefix, so
-- local-taxation.abatement counts for Jobs and workforce and water-fluoridation.p1-fluoridate for Access to health care.
-- A slug no topic asks (none today) keeps its prefix topic.
side as (
    select
        coalesce(q.topic_id, s.topic_id) as topic_id,
        s.proposition_slug, m.jurisdiction_id, s.video_id, s.speaker_label, s.speaker_group, s.side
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

sides as (
    select a.*, m.meetings_public_for, m.meetings_public_against, m.meetings_public_mixed
    from side_slug as a
    join side_slug_meeting as m using (topic_id, proposition_slug, jurisdiction_id)
    union all
    select a.*, m.meetings_public_for, m.meetings_public_against, m.meetings_public_mixed
    from side_all as a
    join side_all_meeting_agg as m using (topic_id, proposition_slug, jurisdiction_id)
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

keys as (
    select topic_id, proposition_slug, jurisdiction_id from sides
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
    pr.meetings_read::integer                                              as meetings_read,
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
    coalesce(d.meetings, 0)::integer                                       as meetings_discussed,
    coalesce(rc.recorded_meetings, 0)::integer                             as recorded_meetings,
    (coalesce(rc.recorded_meetings, 0) >= 20 and coalesce(d.meetings, 0) >= 3)::boolean as meets_floor,
    pr.loaded_at::timestamptz                                              as loaded_at
from keys as k
join place_read as pr on pr.jurisdiction_id = k.jurisdiction_id
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = k.jurisdiction_id
left join sides as s
    on s.topic_id = k.topic_id and s.proposition_slug = k.proposition_slug and s.jurisdiction_id = k.jurisdiction_id
left join vote as v
    on v.topic_id = k.topic_id and v.proposition_slug = k.proposition_slug and v.jurisdiction_id = k.jurisdiction_id
left join {{ ref('topic_place_meeting') }} as d
    on d.topic_id = k.topic_id and d.jurisdiction_id = k.jurisdiction_id
left join recorded as rc on rc.jurisdiction_id = k.jurisdiction_id
