/*
    public.topic_place_meeting — a topic story's meetings per government (#1349), for the state county map
    (StoryCountyMap) and topic_place_reading's meetings_discussed / meets_floor.

    GRAIN: one row per (topic_id, jurisdiction_id): the distinct meetings (meeting_source_map.meeting_key) on the topic
    whose recording is attached to that government (event_youtube_with_jurisdiction, one government per video), plus
    the AI reading of those meetings (topic_meeting_lean, the same counts and thresholds as the state map's /state-map).

    SAME MEETINGS AS topic_meeting_year (#3716): both read int_topic_meeting_key (data_center_meeting_mention for data
    centers, int_transcript_keyword_topic for the rest; one row per meeting_key, main copy first; dated, not in the
    future; no student events). So for a state and topic, sum(meetings) here is at most topic_meeting_year's total
    (a dbt test); the difference is the unplaced meetings.

    PLACED: a meeting counts here only when its government (its main copy's YouTube government first, else the copy
    kept's)
      * is in jurisdictions,
      * is in the same state as the meeting (a recording filed under another state's government is left out, so a
        town is never drawn on the wrong state), and
      * can be drawn: a county by its geoid, or any government with coordinates (the front end then places it in the
        county its point falls in, by point-in-polygon on the county shapes it already loads; jurisdictions has no
        city -> county link).
    Every other meeting is "unplaced": the API reports state total minus sum(meetings) and the map footnotes it.

    REFRESH (#3716): incremental delete+insert by topic_id. A build replaces every topic the source has now, so topics
    already placed pick up new meetings, and keeps the rows of a topic the source no longer has (the table is on the
    protected list: never rebuild it from scratch).

    The lean counts are an AI reading (Jev) per meeting, never counted speakers, never tied to a person.

    PK : topic_place_meeting_id = md5(topic_id|jurisdiction_id)
    FK : topic_id -> civicsearch_topic, jurisdiction_id -> jurisdictions
*/

with meeting as (
    select m.topic_id, m.video_id, m.meeting_key, m.state_code
    from {{ ref('int_topic_meeting_key') }} as m
    where m.state_code is not null
),

video as (
    select distinct on (video_id) video_id, nullif(trim(jurisdiction_id), '') as jurisdiction_id
    from {{ ref('event_youtube_with_jurisdiction') }}
    where video_id is not null
    order by video_id
),

placed as (
    select
        m.topic_id,
        m.video_id,
        m.meeting_key,
        j.jurisdiction_id,
        j.state_code,
        j.state_name,
        coalesce(nullif(trim(j.name), ''), j.display_name) as jurisdiction_name,
        j.jurisdiction_type,
        j.geoid,
        j.latitude,
        j.longitude
    from meeting as m
    left join video as vk on vk.video_id = m.meeting_key
    left join video as vv on vv.video_id = m.video_id
    join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = coalesce(vk.jurisdiction_id, vv.jurisdiction_id)
    where j.state_code = m.state_code
      and (
          (j.jurisdiction_type = 'county' and j.geoid is not null)
          or (j.latitude is not null and j.longitude is not null)
      )
),

lean as (
    select
        t.topic_id,
        t.video_id,
        t.public_lean,
        t.public_lean_p,
        t.public_against,
        t.public_for,
        t.officials_sided_against_public
    from {{ ref('topic_meeting_lean') }} as t
)

select
    md5(p.topic_id::text || '|' || p.jurisdiction_id)::text                         as topic_place_meeting_id,
    p.topic_id::integer                                                              as topic_id,
    p.jurisdiction_id::text                                                          as jurisdiction_id,
    max(p.state_code)::text                                                          as state_code,
    max(p.state_name)::text                                                          as state,
    max(p.jurisdiction_name)::text                                                   as jurisdiction_name,
    max(p.jurisdiction_type)::text                                                   as jurisdiction_type,
    max(p.geoid)::text                                                               as geoid,
    max(p.latitude)::double precision                                                as latitude,
    max(p.longitude)::double precision                                               as longitude,
    count(distinct p.meeting_key)::integer                                           as meetings,
    count(distinct p.meeting_key) filter (where l.video_id is not null)::integer     as lean_meetings,
    count(distinct p.meeting_key) filter (where l.public_against)::integer           as public_against_meetings,
    count(distinct p.meeting_key) filter (where l.public_for)::integer               as public_for_meetings,
    count(distinct p.meeting_key) filter (
        where l.public_lean = 'mixed'
           or (l.public_lean in ('mostly_opposed', 'mostly_supportive') and coalesce(l.public_lean_p, 0) < 0.7)
    )::integer                                                                       as no_side_meetings,
    count(distinct p.meeting_key) filter (where l.public_lean = 'did_not_speak')::integer as silent_meetings,
    count(distinct p.meeting_key) filter (where l.officials_sided_against_public)::integer as disagreement_meetings
from placed as p
-- The reading of the copy kept, else of the main copy (one reading per meeting, so no meeting counts on two sides).
left join lean as lv
    on lv.topic_id = p.topic_id and lv.video_id = p.video_id
left join lean as lk
    on lv.video_id is null and lk.topic_id = p.topic_id and lk.video_id = p.meeting_key
cross join lateral (
    select
        coalesce(lv.video_id, lk.video_id)                                      as video_id,
        case when lv.video_id is not null then lv.public_lean else lk.public_lean end     as public_lean,
        case when lv.video_id is not null then lv.public_lean_p else lk.public_lean_p end as public_lean_p,
        case when lv.video_id is not null then lv.public_against else lk.public_against end as public_against,
        case when lv.video_id is not null then lv.public_for else lk.public_for end       as public_for,
        case when lv.video_id is not null then lv.officials_sided_against_public
             else lk.officials_sided_against_public end                         as officials_sided_against_public
) as l
group by p.topic_id, p.jurisdiction_id
