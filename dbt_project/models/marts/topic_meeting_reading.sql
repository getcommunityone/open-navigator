/*
    topic_meeting_reading (#3036): the unit readings per meeting, so a topic map can count a period (the past three
    months, the past year, all time) and not only all time.

    GRAIN: one row per topic_slug + video_id: a meeting read for the topic. An Open Publica meeting's video_id is
           'openpublica:<meeting_id>'.
    PK : (topic_slug, video_id)
    FK : jurisdiction_id -> jurisdictions (null when the meeting matches no county; place_key is then 'unplaced')

    The same meetings, rules and counts as topic_place_reading, one step before they are added up per place: a place's
    row there is the sum of its meetings here (test assert_topic_meeting_reading_adds_up_to_places). So a count for a
    period is the sum of the meetings dated in it, and "all time" is the place table's number. A meeting with no known
    date (meeting_date null) is in no dated period, only in all time.

    discussion is what the unit readings established for the meeting: 'confirmed' (the topic came up), 'unclear' (it
    used the words, but that the topic came up is not established) or 'not_topic'. A meeting's comment counts are above
    zero only when it is confirmed. Counts only: no words and no names.
*/

with established as (
    -- The same rule as topic_place_reading: a topic is here for a state only once its units were read and its on-topic
    -- answers passed the topic gate.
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

unit_counts as (
    select
        u.topic_slug,
        u.video_id,
        count(*) filter (where u.counts_as = 'public_comment')::integer                                   as public_comments,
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
    group by 1, 2
)

select
    m.topic_slug::text                                          as topic_slug,
    m.topic_id::integer                                         as topic_id,
    m.video_id::text                                            as video_id,
    m.source::text                                              as source,
    m.state_code::text                                          as state_code,
    m.state::text                                               as state,
    m.meeting_date::date                                        as meeting_date,
    m.place_key::text                                           as place_key,
    m.jurisdiction_id::text                                     as jurisdiction_id,
    m.jurisdiction_name::text                                   as jurisdiction_name,
    m.jurisdiction_type::text                                   as jurisdiction_type,
    m.county_geoid::text                                        as county_geoid,
    m.discussion::text                                          as discussion,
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
    uc.last_read_at::timestamptz                                as last_read_at
from meeting as m
left join unit_counts as uc
    on uc.topic_slug = m.topic_slug and uc.video_id = m.video_id
