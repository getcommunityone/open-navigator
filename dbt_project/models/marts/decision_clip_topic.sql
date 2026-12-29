{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'serving', 'decisions', 'clips', 'topic'],
        contract={'enforced': true},
        indexes=[
            {'columns': ['topic_id', 'event_decision_id']}
        ]
    )
}}

/*
    The topics of each decision clip (#5432). GRAIN: one row per (event_decision_id, topic_id).
    PK: (event_decision_id, topic_id). FKs: event_decision_id -> decision_clip, topic_id -> civicsearch_topic.
    Topics come from the decision's own text (int_decision_topic); a clip with no phrase match has no row.
*/

select
    t.event_decision_id,
    t.topic_id::integer as topic_id
from {{ ref('int_decision_topic') }} as t
inner join {{ ref('decision_clip') }} as c on c.event_decision_id = t.event_decision_id
inner join {{ ref('civicsearch_topic') }} as s on s.topic_id = t.topic_id::integer
