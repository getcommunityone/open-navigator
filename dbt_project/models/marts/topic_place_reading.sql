/*
    topic_place_reading (#3025, from #3006): a topic map's numbers per government, from the unit readings. Every topic
    whose units were read is here, data centers included.

    GRAIN: one row per topic_slug + state_code + place_key. place_key is a jurisdiction_id, or 'unplaced' for the state's meetings
           that match no county (kept out of every county total, never guessed into one).
    PK : (topic_slug, state_code, place_key)
    FK : jurisdiction_id -> jurisdictions (null on the unplaced row)

    Two separate counts, never added together:
      discussion_meetings  meetings where the topic came up (Jev confirms a unit is about it)
      public_comments      comments by members of the public about the topic, with their groups
                           (comments_for + comments_against + comments_question + comments_neutral + comments_unclear)
    And one line of its own: summary_comments, the comments reported in Open Publica's AI summary. A summary is not a
    transcript, so these are never part of public_comments.

    A meeting found on YouTube and in Open Publica, or on two YouTube channels, is one meeting (the builder marks the
    other record duplicate). School boards, student events, other states' recordings and non-meetings are not here.
    meetings_unclear counts read meetings where it is not established that the topic came up: they are left out of
    discussion_meetings.

    A topic and state has rows only once its units were read and its on-topic answers passed the topic gate (seed
    unit_reading_gate). A topic that was cut into units but not read, or that is below its topic gate, has no row.
*/

with established as (
    -- A topic is on a state's map only once its units were read and its on-topic answers passed the topic gate. Until
    -- then nothing about it is established, so it has no row here and the API answers available: false: its map keeps
    -- what it drew before, rather than turning into a map where every meeting is "unclear".
    select distinct u.topic_slug, u.state_code
    from {{ ref('topic_unit_reading') }} as u
    where u.about_topic is not null
),

meeting as (
    select
        m.*,
        coalesce(m.jurisdiction_id, 'unplaced') as place_key
    from {{ ref('int_topic_reading__meeting') }} as m
    inner join established as e on e.topic_slug = m.topic_slug and e.state_code = m.state_code
    where m.status = 'read'
),

meeting_counts as (
    select
        m.topic_slug, m.state_code, m.place_key,
        max(m.topic_id)                                                            as topic_id,
        max(m.state)                                                               as state,
        count(*) filter (where m.discussion = 'confirmed')::integer                as discussion_meetings,
        count(*) filter (where m.discussion = 'confirmed' and m.source = 'youtube')::integer     as discussion_meetings_youtube,
        count(*) filter (where m.discussion = 'confirmed' and m.source = 'openpublica')::integer as discussion_meetings_openpublica,
        count(*) filter (where m.discussion = 'unclear')::integer                  as meetings_unclear,
        min(m.meeting_date) filter (where m.discussion = 'confirmed')              as first_meeting_date,
        max(m.meeting_date) filter (where m.discussion = 'confirmed')              as last_meeting_date
    from meeting as m
    group by 1, 2, 3
),

unit_counts as (
    select
        u.topic_slug,
        u.state_code,
        coalesce(u.jurisdiction_id, 'unplaced') as place_key,
        count(*) filter (where u.counts_as = 'public_comment')::integer                                   as public_comments,
        count(distinct u.video_id) filter (where u.counts_as = 'public_comment')::integer                 as meetings_with_public_comment,
        count(*) filter (where u.comment_group = 'for')::integer                                          as comments_for,
        count(*) filter (where u.comment_group = 'against')::integer                                      as comments_against,
        count(*) filter (where u.comment_group = 'asked_question')::integer                               as comments_question,
        count(*) filter (where u.comment_group = 'neutral')::integer                                      as comments_neutral,
        count(*) filter (where u.comment_group = 'unclear')::integer                                      as comments_unclear,
        count(*) filter (where u.counts_as = 'public_comment' and u.asks_question)::integer               as public_questions,
        count(*) filter (where u.counts_as = 'passage' and u.unit_kind <> 'window')::integer              as passages_role_unknown_or_official,
        count(*) filter (where u.counts_as = 'summary_bullet')::integer                                   as summary_comments,
        count(*) filter (where u.counts_as = 'summary_bullet' and u.side = 'for')::integer                as summary_for,
        count(*) filter (where u.counts_as = 'summary_bullet' and u.side = 'against')::integer            as summary_against,
        count(*) filter (where u.counts_as = 'summary_bullet' and u.side = 'neutral')::integer            as summary_neutral,
        count(*) filter (where u.counts_as = 'summary_bullet' and u.side = 'unclear')::integer            as summary_unclear,
        max(u.screened_at)                                                                                as last_read_at
    from {{ ref('topic_unit_reading') }} as u
    where u.meeting_discussion = 'confirmed'
    group by 1, 2, 3
),

place as (
    select distinct on (m.topic_slug, m.state_code, m.place_key)
        m.topic_slug, m.state_code, m.place_key, m.jurisdiction_id, m.jurisdiction_name, m.jurisdiction_type, m.county_geoid
    from meeting as m
    order by m.topic_slug, m.state_code, m.place_key
)

select
    mc.topic_slug::text                              as topic_slug,
    mc.topic_id::integer                             as topic_id,
    mc.state_code::text                              as state_code,
    mc.state::text                                   as state,
    mc.place_key::text                               as place_key,
    p.jurisdiction_id::text                          as jurisdiction_id,
    p.jurisdiction_name::text                        as jurisdiction_name,
    p.jurisdiction_type::text                        as jurisdiction_type,
    p.county_geoid::text                             as county_geoid,
    mc.discussion_meetings,
    mc.discussion_meetings_youtube,
    mc.discussion_meetings_openpublica,
    mc.meetings_unclear,
    coalesce(uc.meetings_with_public_comment, 0)::integer       as meetings_with_public_comment,
    coalesce(uc.public_comments, 0)::integer                    as public_comments,
    coalesce(uc.comments_for, 0)::integer                       as comments_for,
    coalesce(uc.comments_against, 0)::integer                   as comments_against,
    coalesce(uc.comments_question, 0)::integer                  as comments_question,
    coalesce(uc.comments_neutral, 0)::integer                   as comments_neutral,
    coalesce(uc.comments_unclear, 0)::integer                   as comments_unclear,
    coalesce(uc.public_questions, 0)::integer                   as public_questions,
    coalesce(uc.passages_role_unknown_or_official, 0)::integer  as passages_role_unknown_or_official,
    coalesce(uc.summary_comments, 0)::integer                   as summary_comments,
    coalesce(uc.summary_for, 0)::integer                        as summary_for,
    coalesce(uc.summary_against, 0)::integer                    as summary_against,
    coalesce(uc.summary_neutral, 0)::integer                    as summary_neutral,
    coalesce(uc.summary_unclear, 0)::integer                    as summary_unclear,
    mc.first_meeting_date::date                      as first_meeting_date,
    mc.last_meeting_date::date                       as last_meeting_date,
    uc.last_read_at::timestamptz                     as last_read_at
from meeting_counts as mc
inner join place as p
    on p.topic_slug = mc.topic_slug and p.state_code = mc.state_code and p.place_key = mc.place_key
left join unit_counts as uc
    on uc.topic_slug = mc.topic_slug and uc.state_code = mc.state_code and uc.place_key = mc.place_key
