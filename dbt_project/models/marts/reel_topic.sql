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
    union
    select v.reel_id::text as reel_id, 100902::integer as topic_id
    from {{ ref('curated_viral_reel_seed') }} as v
    where v.speaker_adult_verified = true and v.safety_approved = true
    union
    select v.reel_id::text as reel_id, ct.topic_id::integer as topic_id
    from {{ ref('curated_viral_reel_seed') }} as v
    inner join {{ ref('civicsearch_topic') }} as ct on ct.query_id = nullif(btrim(v.topic_slug), '')
    where v.speaker_adult_verified = true and v.safety_approved = true
    union
    select s.reel_id::text as reel_id, ct.topic_id::integer as topic_id
    from {{ ref('curated_side_reel_seed') }} as s
    inner join {{ ref('civicsearch_topic') }} as ct on ct.query_id = nullif(btrim(s.topic_slug), '')
),

-- two topic lists name some questions twice (civicsearch 83 and curated 100135 are both 'affordable-housing'): the higher id
-- stands for the question, as it does in GET /api/reels?topic=
one_id as (
    select topic_id, max(topic_id) over (partition by coalesce(query_id, topic_id::text)) as kept_id
    from {{ ref('civicsearch_topic') }}
)

select distinct n.reel_id::text as reel_id, o.kept_id::integer as topic_id
from named as n
inner join one_id as o on o.topic_id = n.topic_id
inner join {{ ref('reel') }} as r on r.reel_id = n.reel_id
