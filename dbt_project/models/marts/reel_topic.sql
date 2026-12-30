{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'serving', 'clips', 'reels', 'topic'],
        contract={'enforced': true},
        indexes=[
            {'columns': ['topic_id', 'reel_id']}
        ]
    )
}}

/*
    The topics of each clip of Reels (#5698). GRAIN: one row per (reel_id, topic_id).
    PK: (reel_id, topic_id). FKs: reel_id -> reel, topic_id -> civicsearch_topic.
    A decision clip has the topics its own text names (decision_clip_topic), and those said most in the same minute. A topic
    clip has the topic it was made for, and any other whose busiest minute starts within 30 seconds of it.
*/

with named as (
    select event_decision_id as reel_id, topic_id from {{ ref('decision_clip_topic') }}
    union
    select reel_id, topic_id from {{ ref('int_reel_topic_clip') }}
)

select n.reel_id::text as reel_id, n.topic_id::integer as topic_id
from named as n
inner join {{ ref('reel') }} as r on r.reel_id = n.reel_id
