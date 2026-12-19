{{ config(materialized='table', tags=['meeting_comments', 'topics', 'serving'],
    post_hook=["create index if not exists {{ this.name }}_state_topic_idx on {{ this }} (state_code, topic_id)"]) }}

/*
    Public comment on a topic, per government (#2961): what the people who spoke at the microphone said, so the topic
    map can show where the public came out for (+), against (-), asked a question (?) or spoke without taking a side.
    Grain: one row per (topic_id, jurisdiction_id). Free, no model: the topic is a curated_topics keyword in the
    comment itself (int_meeting_comment__flags.topic_ids), the side is the comment's stance_shape cue (#1383) and the
    question is meeting_comment.asks_question.

    Each comment counts in exactly one bucket, so the four add up to comments:
      * for:      stance_shape clear_for;
      * against:  clear_against, against_concept_open_to_terms (against as it stands), for_concept_against_project
                  (against this project);
      * question: no side, and the commenter asked something;
      * neutral:  the rest (concerns_only, conditional, unclear) - heard, no side, no question.
    Only adult public commenters count (is_public_comment, not possible_minor). Open Publica public comments
    (topic_openpublica_comment, #2982) are added for any (video_id, topic_id) not already counted from YouTube, so a
    meeting in both sources is counted once (as YouTube rows). These are counts in one place, not a trend: comparing
    places or years uses shares of recorded meetings (CLAUDE.md, #2559).
*/

with yt as (
    select
        t.topic_id,
        mc.jurisdiction_id,
        mc.video_id as meeting_key,
        mc.state,
        'youtube' as source,
        case
            when mc.stance_shape = 'clear_for' then 'for'
            when mc.stance_shape in ('clear_against', 'against_concept_open_to_terms', 'for_concept_against_project')
                then 'against'
            when mc.asks_question then 'question'
            else 'neutral'
        end as bucket
    from {{ ref('meeting_comment') }} as mc
    cross join lateral unnest(mc.topic_ids) as t(topic_id)
    where mc.is_public_comment
      and not coalesce(mc.possible_minor, false)
      and mc.jurisdiction_id is not null
),

op as (
    select
        oc.topic_id,
        oc.jurisdiction_id,
        'openpublica:' || oc.meeting_id as meeting_key,
        oc.state,
        'openpublica' as source,
        case
            when oc.side = 'for' then 'for'
            when oc.side = 'against' then 'against'
            when oc.side = 'asked_question' then 'question'
            else 'neutral'
        end as bucket
    from {{ ref('topic_openpublica_comment') }} as oc
    where oc.jurisdiction_id is not null
),

c as (
    select * from yt
    union all
    select * from op
)

select
    c.topic_id::int                                                  as topic_id,
    c.jurisdiction_id::text                                          as jurisdiction_id,
    max(j.state_code)::text                                          as state_code,
    max(c.state)::text                                               as state,
    count(distinct c.meeting_key)::int                               as meetings_with_public_comment,
    count(*)::int                                                    as comments,
    (count(*) filter (where c.source = 'youtube'))::int              as youtube_comments,
    (count(*) filter (where c.source = 'openpublica'))::int          as openpublica_comments,
    (count(*) filter (where c.bucket = 'for'))::int                  as comments_for,
    (count(*) filter (where c.bucket = 'against'))::int              as comments_against,
    (count(*) filter (where c.bucket = 'question'))::int             as comments_question,
    (count(*) filter (where c.bucket = 'neutral'))::int              as comments_neutral
from c
inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = c.jurisdiction_id
group by c.topic_id, c.jurisdiction_id
