{{ config(materialized='view', tags=['intermediate', 'legislation', 'topic']) }}

/*
    int_topic_bill_match_hash (#2698) — one row per curated topic, fingerprinting every seed input that
    determines whether a bill matches that topic in int_topic_bill_match:
      - curated_topics.topic_id, curated_topics.query_id, curated_topics.keywords
      - topic_legislation_scope.drop_keywords, require_pattern, exclude_pattern
      - topic_legislation_scope global '*' exclude_pattern

    Uses jsonb_build_array(...)::text so '|' characters inside keywords or regex patterns cannot collide across
    fields. When any input changes, topic_match_hash changes and int_topic_bill_match re-scans all state bills
    for the affected topic(s) without re-scanning unchanged topics.
*/

select
    t.topic_id::integer                                             as topic_id,
    t.query_id::text                                                as topic_query_id,
    md5(
        jsonb_build_array(
            t.topic_id,
            coalesce(t.query_id, ''),
            coalesce(t.keywords, ''),
            coalesce(sc.drop_keywords, ''),
            coalesce(sc.require_pattern, ''),
            coalesce(sc.exclude_pattern, ''),
            coalesce(g.exclude_pattern, '')
        )::text
    )::text                                                         as topic_match_hash
from {{ ref('curated_topics') }} t
left join {{ ref('topic_legislation_scope') }} sc on sc.topic_query_id = t.query_id
left join {{ ref('topic_legislation_scope') }} g on g.topic_query_id = '*'
