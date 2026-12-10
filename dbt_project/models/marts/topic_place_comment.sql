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
    Only adult public commenters count (is_public_comment, not possible_minor). These are counts in one place, not a
    trend: comparing places or years uses shares of recorded meetings (CLAUDE.md, #2559).
*/

with c as (
    select
        t.topic_id,
        mc.jurisdiction_id,
        mc.video_id,
        mc.state,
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
)

select
    c.topic_id::int                                                  as topic_id,
    c.jurisdiction_id::text                                          as jurisdiction_id,
    max(j.state_code)::text                                          as state_code,
    max(c.state)::text                                               as state,
    count(distinct c.video_id)::int                                  as meetings_with_public_comment,
    count(*)::int                                                    as comments,
    (count(*) filter (where c.bucket = 'for'))::int                  as comments_for,
    (count(*) filter (where c.bucket = 'against'))::int              as comments_against,
    (count(*) filter (where c.bucket = 'question'))::int             as comments_question,
    (count(*) filter (where c.bucket = 'neutral'))::int              as comments_neutral
from c
inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = c.jurisdiction_id
group by c.topic_id, c.jurisdiction_id
